
import functools
import time
import uuid
from typing import Callable, Any, Optional, Dict

from src.utils.logger import AgentLogger
from src.errors.base_error import BaseAppError


_logger = AgentLogger()


def make_run_id() -> str:
    return str(uuid.uuid4())


def safe_call(fallback: Any = None, catch_exceptions: tuple = (Exception,)):
    """
    Decorator to make agent methods robust:
    - catches exceptions (BaseAppError preferred)
    - logs structured error + runtime
    - returns a fallback value (so pipeline keeps going)
    Usage:
        @safe_call(fallback=None)
        def load_data(...):
            ...
    """
    def decorator(fn: Callable):
        @functools.wraps(fn) 
        def wrapper(*args, **kwargs):
            run_id = kwargs.pop("_run_id", None) or make_run_id()
            start = time.time()
            agent_name = getattr(args[0], "__class__", type(None)).__name__ if args else fn.__name__

            try:
                result = fn(*args, **kwargs)
                _logger.log_runtime(
                    f"{agent_name}.{fn.__name__}",
                    start,
                    {"status": "success", "run_id": run_id}
                )
                return result
            except BaseAppError as be:
                _logger.log_error(
                    f"{agent_name}.{fn.__name__}",
                    f"BaseAppError: {be}",
                    {"run_id": run_id, **be.to_dict()}
                )
                _logger.log_runtime(
                    f"{agent_name}.{fn.__name__}",
                    start,
                    {"status": "failed_base_error", "run_id": run_id}
                )
                return fallback
            except catch_exceptions as e:
                # generic exception - wrap minimal context
                _logger.log_error(
                    f"{agent_name}.{fn.__name__}",
                    f"Unhandled exception: {str(e)}",
                    {"run_id": run_id}
                )
                _logger.log_runtime(
                    f"{agent_name}.{fn.__name__}",
                    start,
                    {"status": "failed_exception", "run_id": run_id}
                )
                return fallback
        return wrapper
    return decorator
