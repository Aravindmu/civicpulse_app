import contextvars
import json
import logging
from datetime import datetime, timezone

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
entry_point_var: contextvars.ContextVar[str] = contextvars.ContextVar("entry_point", default="http")

SENSITIVE_KEYS = {"password", "token", "secret", "authorization", "otp", "refresh", "access"}


def _scrub(data):
    if isinstance(data, dict):
        return {
            k: ("***" if any(s in str(k).lower() for s in SENSITIVE_KEYS) else _scrub(v))
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [_scrub(i) for i in data]
    return data


class JsonLogFormatter(logging.Formatter):
    """Emit single-line structured JSON logs with correlation ID and scrubbed fields."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "requestId": request_id_var.get(),
            "entryPoint": entry_point_var.get(),
            "message": record.getMessage(),
        }
        extra_data = getattr(record, "extra_data", None)
        if isinstance(extra_data, dict):
            payload["data"] = _scrub(extra_data)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)
