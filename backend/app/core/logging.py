"""Structured logging configuration without secret leakage."""

import logging
import sys
from typing import Any

import structlog
from structlog.types import FilteringBoundLogger

from app.core.config import settings


def _scrub_secrets(logger: Any, method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Remove sensitive fields from log events."""
    sensitive_keys = {
        "password",
        "secret",
        "token",
        "access_key",
        "secret_key",
        "api_key",
        "authorization",
        "cookie",
        "session",
        "credit_card",
        "ssn",
        "dob",
        "address",
        "phone",
        "email",
    }

    def scrub_dict(d: dict[str, Any]) -> dict[str, Any]:
        result = {}
        for k, v in d.items():
            k_lower = k.lower()
            if any(sensitive in k_lower for sensitive in sensitive_keys):
                result[k] = "***REDACTED***"
            elif isinstance(v, dict):
                result[k] = scrub_dict(v)
            elif isinstance(v, list):
                result[k] = [scrub_dict(item) if isinstance(item, dict) else item for item in v]
            else:
                result[k] = v
        return result

    return scrub_dict(event_dict)


def configure_logging() -> None:
    """Configure structlog for structured JSON logging."""
    timestamper = structlog.processors.TimeStamper(fmt="iso", utc=True)

    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        timestamper,
        _scrub_secrets,
        structlog.processors.format_exc_info,
    ]

    if settings.is_development:
        # Pretty console output for development
        structlog.configure(
            processors=[
                *shared_processors,
                structlog.dev.ConsoleRenderer(colors=True),
            ],
            wrapper_class=structlog.stdlib.BoundLogger,
            logger_factory=structlog.stdlib.LoggerFactory(),
            cache_logger_on_first_use=True,
        )
    else:
        # JSON output for production
        structlog.configure(
            processors=[
                *shared_processors,
                structlog.processors.JSONRenderer(),
            ],
            wrapper_class=structlog.stdlib.BoundLogger,
            logger_factory=structlog.stdlib.LoggerFactory(),
            cache_logger_on_first_use=True,
        )

    # Configure stdlib logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level),
    )

    # Quiet noisy libraries
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


def get_logger(name: str) -> FilteringBoundLogger:
    """Get a structured logger instance."""
    return structlog.get_logger(name)
