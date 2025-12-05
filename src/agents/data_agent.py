# src/agents/data_agent.py
import pandas as pd
import numpy as np
import time
from typing import Optional, Dict, Any, List

from src.utils.logger import AgentLogger
from src.utils.error_utils import safe_call
from src.errors.data_error import DataError

# Primary schema (versioned)
SCHEMA_VERSION = "v1"
REQUIRED_COLUMNS = [
    "campaign_name", "adset_name", "date",
    "spend", "impressions", "clicks",
    "ctr", "purchases", "revenue", "roas",
    "creative_type", "creative_message",
    "audience_type", "platform", "country"
]

# Soft defaults for numeric columns
FILL_DEFAULTS = {
    "spend": 0.0, "impressions": 0.0, "clicks": 0.0,
    "purchases": 0.0, "revenue": 0.0, "roas": 0.0, "ctr": 0.0
}


class DataAgent:
    """
    High-Bar DataAgent:
    - schema/version checking + extra-column warnings
    - safe loading (raises DataError on fatal issues)
    - derived metrics (cpc, conversion_rate)
    - last7 vs prev7 summary
    - drift detection (z-score + pct change)
    - stable fallbacks and detailed logging
    """

    def __init__(self, data_path: str = "data/raw_dataset.csv"):
        self.data_path = data_path
        self.logger = AgentLogger()
        self.schema_version = SCHEMA_VERSION

    # -------------------------
    # Schema utils
    # -------------------------
    def _missing_columns(self, df: pd.DataFrame) -> List[str]:
        return [col for col in REQUIRED_COLUMNS if col not in df.columns]

    def _extra_columns(self, df: pd.DataFrame) -> List[str]:
        return [col for col in df.columns if col not in REQUIRED_COLUMNS]

    # -------------------------
    # Load & preprocess
    # -------------------------
    @safe_call(fallback=None)
    def load_data(self) -> Optional[pd.DataFrame]:
        """
        Load CSV, normalize column names, cast types, fill NA safely,
        compute derived metrics. Raises DataError for fatal issues.
        Returns DataFrame or None on failure (safe_call will catch exceptions).
        """
        start = time.time()

        # 1) Read CSV
        try:
            df = pd.read_csv(self.data_path)
        except Exception as e:
            raise DataError("Failed to read CSV", context={"path": self.data_path, "error": str(e)})

        # 2) Normalize column names
        df.columns = [c.lower().strip().replace(" ", "_") for c in df.columns]

        # 3) Date parsing
        df["date"] = pd.to_datetime(df.get("date"), errors="coerce")

        # 4) Schema checks
        missing = self._missing_columns(df)
        if missing:
            # Fatal for pipeline — raise structured DataError
            raise DataError("Missing required columns", context={"missing": missing})

        extra = self._extra_columns(df)
        if extra:
            # Not fatal but important for schema governance
            self.logger.log_warn(
                "DataAgent.load_data",
                f"Extra/unexpected columns detected: {len(extra)}",
                {"extra_columns": extra}
            )

        # 5) Fill defaults & cast numeric columns safely
        df = df.fillna({**FILL_DEFAULTS})

        for col in FILL_DEFAULTS.keys():
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(float(FILL_DEFAULTS[col]))

        # 6) Sorting and index reset
        try:
            df = df.sort_values("date").reset_index(drop=True)
        except Exception:
            # if sort fails (bad dates), continue but log
            self.logger.log_warn("DataAgent.load_data", "Sorting by date failed; proceeding without sort")

        # 7) Derived metrics with robust guards
        EPS = 1e-6
        df["cpc"] = df["spend"] / (df["clicks"] + EPS)
        df["conversion_rate"] = df["purchases"] / (df["clicks"] + EPS)

        # 8) Basic sanity checks (very small or extremely large values)
        anomalies = []
        if (df["ctr"] < 0).any() or (df["spend"] < 0).any():
            anomalies.append("negative_values_detected")
        if df["cpc"].replace([np.inf, -np.inf], np.nan).fillna(0).abs().max() > 1e6:
            anomalies.append("extreme_cpc_values")

        if anomalies:
            self.logger.log_warn(
                "DataAgent.load_data",
                "Data anomalies detected",
                {"anomalies": anomalies}
            )

        # Final runtime log
        self.logger.log_runtime(
            "DataAgent.load_data",
            start,
            {"rows": len(df), "schema_version": self.schema_version}
        )

        return df

    # -------------------------
    # Summary metrics (7-day comparison)
    # -------------------------
    @safe_call(fallback={})
    def get_summary_metrics(self, df: Optional[pd.DataFrame]) -> Dict[str, Any]:
        """
        Compute last 7 days vs previous 7 days metrics, attach drift.
        Returns {} if failing or not enough data.
        """
        start = time.time()

        if df is None:
            raise DataError("get_summary_metrics called with df=None")

        if len(df) < 14:
            # Not enough data; return empty but logged
            self.logger.log_warn("DataAgent.get_summary_metrics", "Insufficient rows for 14-day comparison", {"n_rows": len(df)})
            return {}

        # ensure numeric columns exist
        for col in ["spend", "impressions", "clicks", "ctr", "cpc", "conversion_rate", "roas"]:
            if col not in df.columns:
                # Defensive: should not happen if load_data validated schema
                self.logger.log_error("DataAgent.get_summary_metrics", f"Missing metric column: {col}", {"available": list(df.columns)})
                return {}

        last7 = df.tail(7)
        prev7 = df.tail(14).head(7)

        def safe_mean(series: pd.Series) -> float:
            try:
                return float(round(series.mean(), 6))
            except Exception:
                return 0.0

        def extract(col: str) -> Dict[str, float]:
            return {
                "last7": safe_mean(last7[col]),
                "prev7": safe_mean(prev7[col]),
                "change": round(safe_mean(last7[col]) - safe_mean(prev7[col]), 6),
            }

        metrics_list = ["spend", "impressions", "clicks", "ctr", "cpc", "conversion_rate", "roas"]
        metrics = {col: extract(col) for col in metrics_list}

        # Compute drift with defensive wrapper
        try:
            drift = self.detect_drift(last7, prev7)
        except Exception as e:
            self.logger.log_error("DataAgent.get_summary_metrics", "Drift detection failed", {"error": str(e)})
            drift = {}

        metrics["drift"] = drift

        self.logger.log_runtime("DataAgent.get_summary_metrics", start, {"metrics_computed": True})
        return metrics

    # -------------------------
    # Drift detection
    # -------------------------
    @safe_call(fallback={})
    def detect_drift(self, last7: pd.DataFrame, prev7: pd.DataFrame) -> Dict[str, Any]:
        """
        Detects statistical drift robustly. Returns drift dict.
        Falls back to {} on error (safe_call).
        """
        start = time.time()

        drift_results: Dict[str, Any] = {}
        metrics_for_drift = ["spend", "ctr", "cpc", "impressions", "roas", "conversion_rate"]
        EPS = 1e-6

        for metric in metrics_for_drift:
            try:
                m_last = float(last7[metric].mean())
                m_prev = float(prev7[metric].mean())
                sd_prev = float(prev7[metric].std())

                if np.isnan(m_prev):
                    m_prev = 0.0
                if np.isnan(m_last):
                    m_last = 0.0
                if np.isnan(sd_prev):
                    sd_prev = 0.0

                if sd_prev == 0.0:
                    z = 0.0 if m_last == m_prev else float("inf")
                else:
                    z = (m_last - m_prev) / sd_prev

                pct_change = ((m_last - m_prev) / (m_prev + EPS)) * 100.0

                if abs(z) == float("inf") or abs(z) > 3.0:
                    severity = "high"
                elif abs(z) > 2.0:
                    severity = "moderate"
                else:
                    severity = "low"

                drift_results[metric] = {
                    "severity": severity,
                    "z_score": None if z == float("inf") else round(z, 3),
                    "change_pct": round(pct_change, 2),
                    "last7": round(m_last, 6),
                    "prev7": round(m_prev, 6),
                }

            except Exception as e:
                # If a metric calculation fails, include a placeholder and continue
                drift_results[metric] = {
                    "severity": "unknown",
                    "z_score": None,
                    "change_pct": 0.0,
                    "last7": None,
                    "prev7": None,
                    "error": str(e)
                }
                self.logger.log_warn("DataAgent.detect_drift", f"Failed computing drift for {metric}", {"error": str(e)})

        high_drifts = [k for k, v in drift_results.items() if v.get("severity") == "high"]
        drift_results["_summary"] = {
            "num_high_drifts": len(high_drifts),
            "high_drifts": high_drifts
        }

        self.logger.log_runtime("DataAgent.detect_drift", start, {"drift_metrics": len(drift_results)})
        return drift_results

    # -------------------------
    # Low-CTR creatives
    # -------------------------
    @safe_call(fallback=[])
    def get_low_ctr_creatives(self, df: Optional[pd.DataFrame], threshold: float = 0.01) -> List[Dict[str, Any]]:
        start = time.time()

        if df is None:
            raise DataError("get_low_ctr_creatives called with df=None")

        # Ensure CTR numeric
        df["ctr"] = pd.to_numeric(df.get("ctr", 0).fillna(0), errors="coerce").fillna(0)

        try:
            low_df = df[df["ctr"] < threshold]
            creatives = low_df[["campaign_name", "adset_name", "creative_message", "ctr"]].to_dict("records")
        except Exception as e:
            self.logger.log_error("DataAgent.get_low_ctr_creatives", f"Failed to extract low ctr creatives: {str(e)}")
            creatives = []

        self.logger.log_runtime("DataAgent.get_low_ctr_creatives", start, {"count": len(creatives)})
        return creatives
