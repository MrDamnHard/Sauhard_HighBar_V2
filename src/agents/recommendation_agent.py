# src/agents/recommendation_agent.py

import json
import uuid
from typing import Dict, Any

from src.utils.llm import LLM
from src.utils.logger import AgentLogger


class RecommendationAgent:
    """
    High-Bar RecommendationAgent:
    - Two-pass reasoning (free-text → structured JSON)
    - Reflection-based JSON repair
    - Guarantees correct schema
    - Allows optional confidence field but enforces structure
    """

    def __init__(self):
        self.llm = LLM()
        self.logger = AgentLogger()

        with open("prompts/recommendation_prompt.md", "r", encoding="utf-8") as f:
            self.analysis_prompt = f.read()

        # First-pass detailed recommendation generation
         

        # Second-pass JSON format converter
        self.json_format_prompt = """
Convert the above strategy analysis into STRICT JSON.

REQUIRED JSON SCHEMA:
{
  "recommendations": [
    {
      "action": "",
      "confidence": 0.0
    }
  ]
}

RULES:
- Only JSON
- Each action must be a short actionable sentence
- confidence must be a float 0–1
- If missing, fill confidence with 0.5
"""

    # ----------------------------------------------------------
    def generate(self, metrics: Dict[str, Any], validated: Dict[str, Any]) -> Dict[str, Any]:
        exec_id = str(uuid.uuid4())

        # ---------------------
        # 1) Free-text generation
        # ---------------------
        raw_prompt = (
            self.analysis_prompt +
            "\n\n# METRICS\n" +
            json.dumps(metrics, indent=2) +
            "\n\n# VALIDATED INSIGHTS\n" +
            json.dumps(validated, indent=2)
        )

        free_text = self.llm.generate(raw_prompt)

        # ---------------------
        # 2) Convert → JSON
        # ---------------------
        json_prompt = free_text + "\n\n" + self.json_format_prompt
        raw_json = self.llm.generate(json_prompt)

        parsed = self._try_parse(raw_json)

        # substring recovery
        if parsed is None:
            parsed = self._substring_repair(raw_json)

        # reflection repair
        if parsed is None:
            parsed = self._reflect_repair(raw_json)

        # final fallback
        if parsed is None:
            parsed = self._fallback()

        # normalization
        result = self._normalize(parsed)

        # logging
        self.logger.log(
            "RecommendationAgent.generate",
            {"exec_id": exec_id},
            {"count": len(result.get("recommendations", []))},
            execution_id=exec_id
        )

        return result

    # ----------------------------------------------------------
    def _try_parse(self, raw):
        try:
            return json.loads(raw)
        except:
            return None

    def _substring_repair(self, raw):
        try:
            s = raw.index("{")
            e = raw.rindex("}") + 1
            return json.loads(raw[s:e])
        except:
            return None

    def _reflect_repair(self, raw):
        fix_prompt = (
            "Your previous output was invalid JSON. Fix it.\n"
            f"{raw[:400]}\n\nUse exactly this schema:\n"
            "{ \"recommendations\": [ { \"action\": \"\", \"confidence\": 0.0 } ] }"
        )
        return self.llm.generate_json(fix_prompt)

    # ----------------------------------------------------------
    def _fallback(self):
        return {
            "recommendations": [
                {"action": "Introduce 2 new creatives", "confidence": 0.5},
                {"action": "Increase spend on high-ROAS adsets", "confidence": 0.5},
            ]
        }

    # ----------------------------------------------------------
    def _normalize(self, parsed):
        recs = parsed.get("recommendations", [])
        cleaned = []

        for r in recs:
            try:
                action = str(r.get("action", "")).strip()
                conf = float(r.get("confidence", 0.5))
                conf = max(0.0, min(1.0, conf))

                if action:
                    cleaned.append({"action": action, "confidence": conf})
            except:
                continue

        if not cleaned:
            cleaned = [{"action": "Refine targeting", "confidence": 0.5}]

        return {"recommendations": cleaned}
