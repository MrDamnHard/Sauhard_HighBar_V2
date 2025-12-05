# src/errors/data_error.py
from .base_error import BaseAppError


class DataError(BaseAppError):
    """
    Raised for dataset-related problems:
      - missing columns
      - corrupted rows
      - I/O failures
    """
    def __init__(self, message: str, context=None):
        super().__init__(message, code="data_error", category="data", context=context)
