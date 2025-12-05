# src/errors/agent_error.py
from .base_error import BaseAppError


class AgentError(BaseAppError):
    """
    Generic agent error: an agent failed to complete a task.
    Use agent_name in context to trace.
    """
    def __init__(self, message: str, context=None):
        super().__init__(message, code="agent_error", category="agent", context=context)


class AgentTimeoutError(AgentError):
    def __init__(self, message: str = "agent_timeout", context=None):
        super().__init__(message, context=context)
        self.code = "agent_timeout"
