# src/utils/llm.py
import json
import time
from typing import Any, Dict, Optional

from src.utils.logger import AgentLogger

# Try to import langchain_ollama Chat wrapper; fall back if not present.
try:
    from langchain_ollama import ChatOllama  # preferred if installed
    _HAS_CHATOLLAMA = True
except Exception:
    _HAS_CHATOLLAMA = False
    ChatOllama = None


class LLM:
    """
    LLM wrapper used by agents.

    - Uses langchain_ollama.ChatOllama when available.
    - Adds an internal retry-enabled runnable via .with_retry().
    - Provides: generate(prompt)->str and generate_json(prompt)->dict.
    - Uses AgentLogger for runtime + error logging.
    """

    def __init__(self, model: str = "llama3", temperature: float = 0.2):
        self.model = model
        self.temperature = temperature
        self.logger = AgentLogger()

        if not _HAS_CHATOLLAMA:
            # If LangChain Ollama wrapper is not available, warn but still allow
            # the wrapper to exist; generate() will return an informative error string.
            self._client = None
            self._client_with_retry = None
            self.logger.log_warn(
                "LLM.__init__",
                "langchain_ollama.ChatOllama not available; LLM will not call a model.",
                {"model": self.model}
            )
            return

        # initialize the ChatOllama runnable
        try:
            self._client = ChatOllama(model=self.model, temperature=self.temperature)

            # Wrap with retry — stop_after_attempt & wait_exponential_jitter are accepted by many
            # LangChain runnable implementations; these params are used elsewhere in your code.
            # If your langchain version uses different names, this still tends to work for common builds.
            try:
                self._client_with_retry = self._client.with_retry(
                    stop_after_attempt=3,
                    wait_exponential_jitter=True,
                )
            except TypeError:
                # Older / different langchain_core API: try without kwargs
                self._client_with_retry = self._client.with_retry()
        except Exception as e:
            self._client = None
            self._client_with_retry = None
            self.logger.log_error("LLM.__init__", f"Failed to initialize ChatOllama: {e}", {"model": self.model})

    # -------------------------
    # Low-level invocation
    # -------------------------
    def _invoke(self, prompt: str) -> str:
        """
        Invoke the underlying LLM runnable (with retry, if present).
        Returns plain text. On failure returns an informative string.
        """
        start = time.time()
        if self._client_with_retry is None:
            msg = "LLM backend not available (langchain_ollama missing)."
            self.logger.log_error("LLM._invoke", msg, {"prompt_sample": prompt[:200]})
            # runtime log
            self.logger.log_runtime("LLM._invoke", start, {"chars": 0, "fallback": True})
            return f"LLM Error: {msg}"

        try:
            # many ChatOllama runnable responses have `.content`. Some return plain str — handle both.
            resp = self._client_with_retry.invoke(prompt)
            # resp may be an object with .content or a plain str
            text = getattr(resp, "content", resp)
            # runtime log
            self.logger.log_runtime("LLM._invoke", start, {"chars": len(text) if isinstance(text, str) else 0})
            return text
        except Exception as e:
            self.logger.log_error("LLM._invoke", f"LLM invocation failed: {e}", {"prompt_sample": prompt[:200]})
            self.logger.log_runtime("LLM._invoke", start, {"error": str(e)})
            return f"LLM Error: {str(e)}"

    # -------------------------
    # Public: text generation
    # -------------------------
    def generate(self, prompt: str) -> str:
        """
        Generate plain text from prompt. Logged and retried at runnable level.
        """
        start = time.time()
        out = self._invoke(prompt)
        # top-level log event
        self.logger.log("LLM.generate", {"prompt_head": prompt[:200]}, {"length": len(out) if isinstance(out, str) else 0})
        # runtime already logged in _invoke
        return out

    # -------------------------
    # Public: JSON-safe generation
    # -------------------------
    def generate_json(self, prompt: str) -> Dict[str, Any]:
        """
        Attempt to generate valid JSON. Steps:
        1) Call model and try json.loads on the raw output.
        2) Try substring extraction between first '{' and last '}'.
        3) Ask the model to 'repair' its previous output into strict JSON.
        4) Final structured fallback (never returns None).
        All steps are logged.
        """
        start = time.time()
        raw = self.generate(prompt)

        # 1) direct parse
        try:
            parsed = json.loads(raw)
            self.logger.log("LLM.generate_json", {"method": "direct"}, {"success": True})
            self.logger.log_runtime("LLM.generate_json", start, {"method": "direct"})
            return parsed
        except Exception:
            # fallthrough
            pass

        # 2) substring extraction
        try:
            s = raw.index("{")
            e = raw.rindex("}") + 1
            cleaned = raw[s:e]
            parsed = json.loads(cleaned)
            self.logger.log("LLM.generate_json", {"method": "substring"}, {"success": True})
            self.logger.log_runtime("LLM.generate_json", start, {"method": "substring"})
            return parsed
        except Exception as e:
            self.logger.log_warn("LLM.generate_json", "substring JSON extraction failed", {"error": str(e), "raw_head": raw[:200]})

        # 3) reflection repair: ask model to fix previous output
        reflection_prompt = (
            "Your previous output was NOT valid JSON. Here is the text you produced:\n\n"
            f"{raw[:1000]}\n\n"
            "Please fix the output to be valid JSON that conforms to the required schema. "
            "Return ONLY JSON (no surrounding text)."
        )

        # attempt repair (use generate to log invocation)
        repaired_raw = self.generate(reflection_prompt)

        try:
            repaired_parsed = json.loads(repaired_raw)
            self.logger.log("LLM.generate_json", {"method": "reflection"}, {"success": True})
            self.logger.log_runtime("LLM.generate_json", start, {"method": "reflection"})
            return repaired_parsed
        except Exception:
            # try substring on repaired
            try:
                s2 = repaired_raw.index("{")
                e2 = repaired_raw.rindex("}") + 1
                cleaned2 = repaired_raw[s2:e2]
                repaired_parsed2 = json.loads(cleaned2)
                self.logger.log("LLM.generate_json", {"method": "reflection_substring"}, {"success": True})
                self.logger.log_runtime("LLM.generate_json", start, {"method": "reflection_substring"})
                return repaired_parsed2
            except Exception as e:
                self.logger.log_error("LLM.generate_json", "reflection repair failed", {"error": str(e), "repaired_sample": repaired_raw[:200]})

        # 4) Final fallback - structured error object
        fallback = {"error": "Invalid JSON", "raw_output": raw}
        self.logger.log("LLM.generate_json", {"method": "fallback"}, {"fallback_used": True})
        self.logger.log_runtime("LLM.generate_json", start, {"fallback_used": True})
        return fallback
