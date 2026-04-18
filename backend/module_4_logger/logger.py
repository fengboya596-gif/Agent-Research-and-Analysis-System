import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        for key in [
            "event",
            "trace_id",
            "stage",
            "cot",
            "page",
            "request_retry",
            "module_name",
            "url",
            "error",
            "source_file",
        ]:
            if hasattr(record, key):
                payload[key] = getattr(record, key)

        return json.dumps(payload, ensure_ascii=True)


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.propagate = False
    return logger


def build_event_fields(
    *,
    stage: str,
    cot: str,
    trace_id: str | None = None,
    page: int | None = None,
    request_retry: dict[str, Any] | None = None,
    module_name: str | None = None,
    url: str | None = None,
    error: str | None = None,
    source_file: str | None = None,
) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "trace_id": trace_id or str(uuid.uuid4()),
        "stage": stage,
        "cot": cot,
    }
    optional = {
        "page": page,
        "request_retry": request_retry,
        "module_name": module_name,
        "url": url,
        "error": error,
        "source_file": source_file,
    }
    for key, value in optional.items():
        if value is not None:
            fields[key] = value
    return fields


def log_event(logger: logging.Logger, level: str, message: str, **fields: Any) -> None:
    extra = {"event": message, **fields}
    if level.lower() == "error":
        logger.error(message, extra=extra)
    elif level.lower() == "warning":
        logger.warning(message, extra=extra)
    else:
        logger.info(message, extra=extra)
