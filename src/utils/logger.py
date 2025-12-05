import json
import uuid
import time
import os
from datetime import datetime, UTC
from typing import Optional, Dict, Any


class AgentLogger:
    """
    Production-grade structured logger:
    - per-run run_id
    - per-event trace_id
    - per-agent execution_id
    - runtime measurement
    - error-level logging
    - retry counters
    - anomaly flags
    """

    def __init__(self, logfile: str = "logs/agent_runs.jsonl"):
        self.logfile = logfile
        self.run_id = str(uuid.uuid4())  # same for the entire pipeline run

        # ensure folder exists
        os.makedirs(os.path.dirname(self.logfile), exist_ok=True)

    # ----------------------------------------------------------------------
    # Internal safe write
    # ----------------------------------------------------------------------
    def _write(self, entry: Dict[str, Any]):
        """Write a log entry safely without breaking pipeline."""
        try:
            with open(self.logfile, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception as e:
            print("[LOGGING ERROR]", e)

    # ----------------------------------------------------------------------
    # Generic logger
    # ----------------------------------------------------------------------
    def log(
        self,
        agent: str,
        input_data: Optional[Dict[str, Any]],
        output_data: Optional[Dict[str, Any]],
        level: str = "INFO",
        retries: int = 0,
        anomaly: Optional[str] = None,
        execution_id: Optional[str] = None,
    ):
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "run_id": self.run_id,
            "trace_id": str(uuid.uuid4()),
            "execution_id": execution_id or str(uuid.uuid4()),
            "agent": agent,
            "level": level,
            "input": input_data,
            "output": output_data,
            "retries": retries,
            "anomaly": anomaly,
        }
        self._write(entry)

    # ----------------------------------------------------------------------
    # Runtime logger
    # ----------------------------------------------------------------------
    def log_runtime(
        self,
        agent: str,
        start_time: float,
        extra: Optional[Dict[str, Any]] = None,
        execution_id: Optional[str] = None,
    ):
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "run_id": self.run_id,
            "trace_id": str(uuid.uuid4()),
            "execution_id": execution_id or str(uuid.uuid4()),
            "agent": agent,
            "level": "INFO",
            "runtime_ms": round((time.time() - start_time) * 1000, 3),
            "extra": extra,
        }
        self._write(entry)

    # ----------------------------------------------------------------------
    # Error logger
    # ----------------------------------------------------------------------
    def log_error(
        self,
        agent: str,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        execution_id: Optional[str] = None,
    ):
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "run_id": self.run_id,
            "trace_id": str(uuid.uuid4()),
            "execution_id": execution_id or str(uuid.uuid4()),
            "agent": agent,
            "level": "ERROR",
            "error": message,
            "context": context,
        }
        self._write(entry)

    # ----------------------------------------------------------------------
    # Warning logger
    # ----------------------------------------------------------------------
    def log_warn(
        self,
        agent: str,
        message: str,
        context: Optional[Dict[str, Any]] = None,
    ):
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "run_id": self.run_id,
            "trace_id": str(uuid.uuid4()),
            "execution_id": str(uuid.uuid4()),
            "agent": agent,
            "level": "WARN",
            "warning": message,
            "context": context,
        }
        self._write(entry)

    # ----------------------------------------------------------------------
    # Summary logger
    # ----------------------------------------------------------------------
    def log_summary(self, summary: Dict[str, Any]):
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "run_id": self.run_id,
            "trace_id": str(uuid.uuid4()),
            "execution_id": "summary",
            "agent": "SYSTEM_SUMMARY",
            "level": "INFO",
            "summary": summary,
        }
        self._write(entry)
