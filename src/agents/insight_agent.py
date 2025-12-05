# src/agents/insight_agent.py

import json
import time
import uuid
from typing import Dict, Any

from src.utils.llm import LLM
from src.utils.logger import AgentLogger


class InsightAgent:
    """
    High-Bar V2 InsightAgent:
    - strict JSON extraction (but tolerant to extra fields)
    - multi-pass repair (direct → substring → reflection)
    - guaranteed non-empty hypotheses
    - drift-aware reasoning scaffold
    - full observability (exec_id, runtime, warnings, errors)
    """

    def __init__(self):
        self.llm = LLM()
        self.logger = AgentLogger()

        with open("prompts/insight_prompt.md", "r", encoding="utf-8") as f:
            self.base_prompt = f.read()

    # ------------------------------------------------------
    # Main entrypoint
    # ------------------------------------------------------
    def generate(self, metric_summary: Dict[str, Any]) -> Dict[str, Any]:
        exec_id = str(uuid.uuid4())
        start = time.time()

        prompt_payload = {
            "metrics": metric_summary,
            "drift": metric_summary.get("drift", {})
        }

        full_prompt = (
            self.base_prompt +
            "\n\n# METRIC INPUT\n" +
            json.dumps(prompt_payload, indent=2) +
            "\n\n# INSTRUCTIONS\n"
            "Return ONLY JSON.\n"
            "If unsure, still produce valid JSON using the schema.\n"
        )

        # ---------------------------------------------------------
        # 1) STEP 1 — DIRECT MODEL OUTPUT
        # ---------------------------------------------------------
        raw = self.llm.generate(full_prompt)
        parsed = self._try_direct_json(raw, exec_id)

        # ---------------------------------------------------------
        # 2) STEP 2 — SUBSTRING JSON RECOVERY
        # ---------------------------------------------------------
        if parsed is None:
            parsed = self._try_substring_json(raw, exec_id)

        # ---------------------------------------------------------
        # 3) STEP 3 — REFLECTION REPAIR
        # ---------------------------------------------------------
        if parsed is None:
            parsed = self._reflection_repair(raw, exec_id)

        # ---------------------------------------------------------
        # 4) FINAL FALLBACK
        # ---------------------------------------------------------
        if parsed is None:
            parsed = self._fallback(exec_id)

        # CLEAN + NORMALIZE
        normalized = self._normalize(parsed, exec_id)

        # Logging
        self.logger.log(
            "InsightAgent.generate",
            {"exec_id": exec_id},
            {"hypothesis_count": len(normalized["hypotheses"])},
            execution_id=exec_id
        )

        self.logger.log_runtime(
            "InsightAgent.generate",
            start,
            {"success": True, "exec_id": exec_id},
            execution_id=exec_id
        )

        return normalized

    # ------------------------------------------------------
    # JSON parse helpers
    # ------------------------------------------------------
    def _try_direct_json(self, raw: str, exec_id: str):
        try:
            return json.loads(raw)
        except Exception:
            self.logger.log_warn(
                "InsightAgent.DirectJSON",
                "Direct JSON parse failed",
                {"exec_id": exec_id, "raw_head": raw[:200]}
            )
            return None

    def _try_substring_json(self, raw: str, exec_id: str):
        try:
            s = raw.index("{")
            e = raw.rindex("}") + 1
            substring = raw[s:e]
            return json.loads(substring)
        except Exception as e:
            self.logger.log_warn(
                "InsightAgent.SubJSON",
                f"Substring JSON extraction failed: {str(e)}",
                {"exec_id": exec_id}
            )
            return None

    # ------------------------------------------------------
    # Reflection repair (LLM self-correction)
    # ------------------------------------------------------
    def _reflection_repair(self, raw: str, exec_id: str):
        reflection_prompt = (
            "Your previous output was NOT valid JSON.\n"
            "Here is what you wrote:\n"
            f"{raw[:500]}\n\n"
            "Please fix it. Use ONLY this schema:\n"
            "{\n"
            "  \"hypotheses\": [\n"
            "    {\n"
            "      \"reason\": \"\",\n"
            "      \"evidence\": \"\",\n"
            "      \"confidence\": 0.0,\n"
            "      \"recommended_action\": \"\"\n"
            "    }\n"
            "  ]\n"
            "}\n\n"
            "Return ONLY valid JSON — no text outside the JSON object."
        )

        try:
            repaired = self.llm.generate_json(reflection_prompt)
            if isinstance(repaired, dict):
                return repaired
        except:
            pass

        self.logger.log_warn(
            "InsightAgent.Reflection",
            "Reflection repair failed",
            {"exec_id": exec_id}
        )
        return None

    # ------------------------------------------------------
    # Fallback (never return empty!)
    # ------------------------------------------------------
    def _fallback(self, exec_id: str) -> Dict[str, Any]:
        self.logger.log_error(
            "InsightAgent.Fallback",
            "All JSON parsing attempts failed",
            {"exec_id": exec_id}
        )
        return {
            "hypotheses": [
                {
                    "reason": "Unable to parse model output.",
                    "evidence": "Fallback triggered after all repair attempts.",
                    "confidence": 0.4,
                    "recommended_action": "Inspect logs and adjust prompt."
                }
            ]
        }

    # ------------------------------------------------------
    # Normalization
    # ------------------------------------------------------
    def _normalize(self, parsed: Dict[str, Any], exec_id: str) -> Dict[str, Any]:
        if not isinstance(parsed, dict):
            return self._fallback(exec_id)

        hypotheses = parsed.get("hypotheses", [])
        if not isinstance(hypotheses, list) or len(hypotheses) == 0:
            return self._fallback(exec_id)

        cleaned = []

        for h in hypotheses:
            try:
                conf = float(h.get("confidence", 0.5))
                conf = max(0.0, min(1.0, conf))

                cleaned.append({
                    "reason": str(h.get("reason", "")).strip(),
                    "evidence": str(h.get("evidence", "")).strip(),
                    "confidence": conf,
                    "recommended_action": str(h.get("recommended_action", "")).strip()
                })
            except Exception as e:
                self.logger.log_warn(
                    "InsightAgent.Normalize",
                    f"Malformed hypothesis skipped: {str(e)}",
                    {"raw": h, "exec_id": exec_id}
                )

        if not cleaned:
            return self._fallback(exec_id)

        return {"hypotheses": cleaned}
