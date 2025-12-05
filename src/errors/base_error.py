# src/errors/base_error.py
from typing import Any, Dict, Optional


class BaseAppError(Exception):
    """
    Base application error. All custom errors should inherit from this.
    Carries structured context for logging and observability.
    """
    def __init__(
        self,
        message: str,
        code: str = "base_error",
        category: str = "internal",
        context: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.category = category
        self.context = context or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "message": self.message,
            "code": self.code,
            "category": self.category,
            "context": self.context,
        }

    def __str__(self) -> str:
        return f"{self.code}: {self.message} | context={self.context}"
