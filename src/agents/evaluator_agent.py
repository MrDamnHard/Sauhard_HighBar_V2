# src/agents/evaluator_agent.py

import time
import uuid
from typing import Tuple, Dict, Any


from src.utils.logger import AgentLogger
from src.utils.error_utils import safe_call
from src.errors.llm_error import LLMError


class EvaluatorAgent:
    """
    High-Bar V2 EvaluatorAgent:
    - Fully defensive (no crashes, uses safe_call)
    - Drift-weighted numeric scoring
    - Detailed runtime & reasoning logs
    - Score breakdown output
    - Handles metric inconsistencies & anomalies
    - Validates hypothesis structure & quality
    """

    def __init__(self):
        self.logger = AgentLogger()

    # ------------------------------------------------------
    # MAIN ENTRYPOINT
    # ------------------------------------------------------
    @safe_call(fallback={"validated_hypotheses": [], "rejected_hypotheses": []})
    def validate(self, metrics: Dict[str, Any], insights: Dict[str, Any]) -> Dict[str, Any]:
        start = time.time()
        exec_id = str(uuid.uuid4())

        drift = metrics.get("drift", {})
        hypotheses = insights.get("hypotheses", [])

        validated = []
        rejected = []

        for h in hypotheses:
            try:
                score, breakdown = self._score_hypothesis(h, metrics, drift, exec_id)
            except Exception as e:
                score = 0.3
                breakdown = {"error": str(e)}

                self.logger.log_error(
                    "EvaluatorAgent.validate",
                    "Numeric scoring crashed, fallback score used",
                    {"hypothesis": h, "exception": str(e)},
                    execution_id=exec_id
                )

            llm_conf = float(h.get("confidence", 0.5))
            final_conf = round(0.4 * score + 0.6 * llm_conf, 3)

            record = {
                "reason": h.get("reason", ""),
                "evidence": h.get("evidence", ""),
                "llm_confidence": llm_conf,
                "quant_confidence": score,
                "final_confidence": final_conf,
                "recommended_action": h.get("recommended_action", ""),
                "scoring_breakdown": breakdown
            }

            if final_conf >= 0.5:
                record["validated"] = True
                validated.append(record)
            else:
                record["validated"] = False
                rejected.append(record)

        result = {
            "validated_hypotheses": validated,
            "rejected_hypotheses": rejected
        }

        # log final summary
        self.logger.log(
            "EvaluatorAgent.validate",
            {"n": len(hypotheses)},
            {
                "validated": len(validated),
                "rejected": len(rejected),
                "exec_id": exec_id
            },
        )

        self.logger.log_runtime(
            "EvaluatorAgent.validate",
            start,
            {"validated": len(validated), "execution_id": exec_id}
        )

        return result

    # ------------------------------------------------------
    # HYPOTHESIS SCORING ENGINE
    # ------------------------------------------------------
    def _score_hypothesis(
    self,
    h: Dict[str, Any],
    metrics: Dict[str, Any],
    drift: Dict[str, Any],
    exec_id: str
) -> Tuple[float, Dict[str, float]]:

        start = time.time()

        reason = (h.get("reason") or "").lower()
        evidence = (h.get("evidence") or "").lower()

        # Safe helpers
        def safe_metric(col, key):
            try:
                return float(metrics.get(col, {}).get(key, 0.0))
            except Exception:
                return 0.0

        def safe_z(col):
            try:
                return drift.get(col, {}).get("z_score", 0) or 0
            except Exception:
                return 0

        # Extract data
        roas_change = safe_metric("roas", "change")
        ctr_change = safe_metric("ctr", "change")
        cpc_change = safe_metric("cpc", "change")
        conv_change = safe_metric("conversion_rate", "change")
        impressions_change = safe_metric("impressions", "change")
        spend_change = safe_metric("spend", "change")

        ctr_z = safe_z("ctr")
        roas_z = safe_z("roas")
        spend_z = safe_z("spend")
        cpc_z = safe_z("cpc")

        # -----------------------------------------------------
        # SCORE CONSTRUCTION
        # -----------------------------------------------------
        score = 0.15  # baseline so nothing is zero
        breakdown = {}

        # ROAS
        if "roas" in reason or "roas" in evidence:
            delta_score = 0.2 if roas_change > 0 else 0.1
            drift_score = 0.1 if abs(roas_z) > 2 else 0
            score += delta_score + drift_score
            breakdown["roas_signal"] = delta_score + drift_score

        # CTR
        if "ctr" in reason or "ctr" in evidence:
            sc = (0.18 if ctr_change > 0 else 0.05)
            dz = 0.1 if abs(ctr_z) > 2 else 0
            score += sc + dz
            breakdown["ctr_signal"] = sc + dz

        # CPC
        if "cpc" in reason or "cost" in reason:
            sc = 0.12 if cpc_change < 0 else 0.05
            dz = 0.08 if abs(cpc_z) > 2 else 0
            score += sc + dz
            breakdown["cpc_signal"] = sc + dz

        # Conversion Rate
        if "conversion" in reason or "cvr" in reason:
            sc = 0.15 if conv_change > 0 else 0.07
            score += sc
            breakdown["cvr_signal"] = sc

        # Spend / Impressions
        if "spend" in reason:
            score += 0.07 if spend_change > 0 else 0
            breakdown["spend_signal"] = 0.07 if spend_change > 0 else 0

        if "impressions" in reason:
            score += 0.07 if impressions_change > 0 else 0
            breakdown["impressions_signal"] = 0.07 if impressions_change > 0 else 0

        # Fatigue / Volatility handling
        if "fatigue" in reason:
            sc = 0.12 if ctr_z < -2 else 0
            score += sc
            breakdown["fatigue_signal"] = sc

        if "volatility" in reason or "unstable" in reason:
            sc = 0.12 if abs(spend_z) > 2 else 0
            score += sc
            breakdown["volatility_signal"] = sc

        # normalize to [0, 1]
        final_score = float(min(1.0, max(0.0, score)))

        # log runtime of scoring
        self.logger.log_runtime(
            "EvaluatorAgent._score_hypothesis",
            start,
            {
                "numeric_score": final_score,
                "exec_id": exec_id,
                "breakdown": breakdown,
            }
        )

        return final_score, breakdown
