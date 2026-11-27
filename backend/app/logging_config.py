"""Structured JSON logs with a request id (issue #43).

``configure_logging()`` sends every log line, including uvicorn's, to stdout as one JSON
object per line, so ``docker compose logs`` and CloudWatch can filter on fields:

    {"ts": "2026-11-27T06:30:00.123Z", "level": "INFO", "logger": "app.request",
     "message": "POST /tickets 201", "request_id": "3f2a...", "method": "POST",
     "route": "/tickets", "status": 201, "duration_ms": 41.7}

``request_id`` is set per API request by the middleware in ``app.main`` and is added to
every line logged while that request runs. Set ``LOG_FORMAT=text`` for plain lines.
"""

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

# The id of the API request being handled, or None outside a request (workers, startup).
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

# Attributes every LogRecord has; anything else came from `extra=` and is logged as a field.
_STANDARD_ATTRS = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}

TEXT_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


class JsonFormatter(logging.Formatter):
    """One JSON object per line: ts, level, logger, message, request_id and any extras."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        request_id = request_id_var.get()
        if request_id:
            entry["request_id"] = request_id
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRS and not key.startswith("_"):
                entry[key] = value
        if record.exc_info:
            entry["exc_info"] = self.formatException(record.exc_info)
        if record.stack_info:
            entry["stack_info"] = self.formatStack(record.stack_info)
        return json.dumps(entry, default=str)


def configure_logging(level: str = "info", fmt: str = "json") -> None:
    """Send all logs to stdout as JSON (or text). Safe to call more than once."""
    handler = logging.StreamHandler(sys.stdout)
    if fmt.strip().lower() == "text":
        handler.setFormatter(logging.Formatter(TEXT_FORMAT))
    else:
        handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())

    # uvicorn sets up its own handlers before it imports the app; route them through ours.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers.clear()
        uvicorn_logger.propagate = True
    # The request middleware logs every request with its id and duration, so uvicorn's
    # access log would only repeat it.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
