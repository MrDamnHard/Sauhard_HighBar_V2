# src/errors/llm_error.py
from .base_error import BaseAppError


class LLMError(BaseAppError):
    """
    Raised for LLM invocation and parsing problems:
      - model not available
      - timeouts
      - bad JSON responses
    """
    def __init__(self, message: str, context=None):
        super().__init__(message, code="llm_error", category="llm", context=context)
