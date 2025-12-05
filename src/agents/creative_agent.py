# src/agents/creative_agent.py

import json
import uuid
import time
from typing import List, Dict, Any

from src.utils.llm import LLM
from src.utils.logger import AgentLogger


class CreativeAgent:
    """
    High-Bar CreativeAgent:
    STEP 1 → generate free-text creative analysis (rich reasoning)
    STEP 2 → convert LLM free text into structured JSON using a second LLM call
    STEP 3 → reflection + substring repair
    Guarantees valid JSON output under new_creatives field.
    """

    def __init__(self):
        self.llm = LLM()
        self.logger = AgentLogger()

        with open("prompts/creative_prompt.md", "r", encoding="utf-8") as f:
            self.creative_prompt = f.read()

        # Strict JSON schema for second pass
        self.format_prompt = """
Your task is to convert the above creative analysis into structured JSON.

REQUIRED STRICT JSON:
{
  "new_creatives": {
    "headlines": [],
    "primary_text": [],
    "hooks": [],
    "ctas": [],
    "offer_angles": [
      {"name": "", "description": ""}
    ]
  }
}

RULES:
- Return ONLY JSON
- Extract relevant items from the analysis
- If any section is missing, return an empty list for it
"""

    # ---------------------------------------------------------
    # Main entrypoint
    # ---------------------------------------------------------
    def generate(self, low_ctr_creatives: List[Dict[str, Any]]) -> Dict[str, Any]:
        exec_id = str(uuid.uuid4())
        start = time.time()

        # -------------------------------
        # 1) Free-text creative analysis
        # -------------------------------
        sample_data = low_ctr_creatives[:10]
        prompt = (
            self.creative_prompt
            + "\n\n# LOW CTR CREATIVES (sample):\n"
            + json.dumps(sample_data, indent=2)
        )

        free_text = self.llm.generate(prompt)

        # -------------------------------
        # 2) Convert free-text → JSON
        # -------------------------------
        json_result = self._convert_to_json(free_text, exec_id)

        # Final guaranteed structure
        result = {
            "analysis": free_text,
            "new_creatives": json_result.get("new_creatives", {})
        }

        # logging
        self.logger.log(
            "CreativeAgent.generate",
            {"low_ctr_sample": len(sample_data)},
            {"sections": list(result["new_creatives"].keys())},
            execution_id=exec_id
        )
        self.logger.log_runtime("CreativeAgent.generate", start, {"exec_id": exec_id})

        return result

    # ---------------------------------------------------------
    # JSON conversion helper
    # ---------------------------------------------------------
    def _convert_to_json(self, free_text: str, exec_id: str) -> Dict[str, Any]:
        # 1) primary attempt
        prompt = free_text + "\n\n" + self.format_prompt
        raw = self.llm.generate(prompt)
        parsed = self._try_parse_json(raw, exec_id)

        # 2) substring recovery
        if parsed is None:
            parsed = self._try_substring_extract(raw, exec_id)

        # 3) reflection repair
        if parsed is None:
            parsed = self._reflect_repair(raw, exec_id)

        # 4) final fallback
        if parsed is None:
            parsed = {"new_creatives": {"headlines": [], "primary_text": [], "hooks": [], "ctas": [], "offer_angles": []}}

        return parsed

    # ---------------------------------------------------------
    def _try_parse_json(self, raw, exec_id):
        try:
            return json.loads(raw)
        except:
            return None

    def _try_substring_extract(self, raw, exec_id):
        try:
            s = raw.index("{")
            e = raw.rindex("}") + 1
            return json.loads(raw[s:e])
        except:
            return None

    def _reflect_repair(self, raw, exec_id):
        fix_prompt = (
            "The previous output was not valid JSON. Please fix it.\n"
            f"{raw[:500]}\n\n"
            "Return STRICT JSON for new creatives:\n"
            "{ \"new_creatives\": { \"headlines\": [], \"primary_text\": [], \"hooks\": [], \"ctas\": [], \"offer_angles\": [] } }"
        )
        return self.llm.generate_json(fix_prompt)
