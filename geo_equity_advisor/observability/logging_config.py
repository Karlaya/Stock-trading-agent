"""Structured JSON logging configured via structlog.

Every emitted log line is valid single-line JSON compatible with Google Cloud
Logging (`severity`, `timestamp`, `trace_id`, `span_id`, `service`), and every
field passes through `PIIRedactor` before serialization so sensitive customer
identifiers never reach stdout or log sinks.
"""

from __future__ import annotations

import logging
import os
import sys
from typing import Any

import structlog

from geo_equity_advisor.observability.pii_redactor import get_pii_redactor
from geo_equity_advisor.observability.tracing import get_current_trace_context

_LOGGING_CONFIGURED = False


def _inject_otel_trace_context(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Attach active OpenTelemetry trace_id and span_id to every JSON log record."""
    ctx = get_current_trace_context()
    event_dict.setdefault("trace_id", ctx["trace_id"])
    event_dict.setdefault("span_id", ctx["span_id"])
    event_dict.setdefault(
        "service", os.getenv("OTEL_SERVICE_NAME", "geo-equity-advisor-agent")
    )
    return event_dict


def _map_gcp_severity(
    _logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Add Google Cloud Logging `severity` field alongside structlog `level`."""
    severity_map = {
        "debug": "DEBUG",
        "info": "INFO",
        "warning": "WARNING",
        "warn": "WARNING",
        "error": "ERROR",
        "exception": "ERROR",
        "critical": "CRITICAL",
    }
    event_dict["severity"] = severity_map.get(method_name.lower(), "INFO")
    return event_dict


def _scrub_pii_from_log_event(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Scrub PII/credentials recursively from all log fields before rendering JSON."""
    redactor = get_pii_redactor()
    scrubbed: dict[str, Any] = {}
    for key, value in event_dict.items():
        scrubbed[key] = redactor.redact_value(value)
    return scrubbed


def configure_structured_logging(
    *,
    log_level: str | None = None,
    stream: Any | None = None,
    force_reconfigure: bool = False,
) -> None:
    """Configure structlog and stdlib logging to emit structured JSON lines."""
    global _LOGGING_CONFIGURED
    if _LOGGING_CONFIGURED and not force_reconfigure and stream is None:
        return

    level_name = (log_level or os.getenv("LOG_LEVEL", "INFO")).upper()
    numeric_level = getattr(logging, level_name, logging.INFO)

    logging.basicConfig(
        format="%(message)s",
        stream=stream or sys.stdout,
        level=numeric_level,
        force=True,
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            _map_gcp_severity,
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
            _inject_otel_trace_context,
            _scrub_pii_from_log_event,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(sort_keys=True),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=stream or sys.stdout),
        cache_logger_on_first_use=False,
    )
    _LOGGING_CONFIGURED = True


def get_logger(name: str = "geo_equity_advisor") -> structlog.BoundLogger:
    """Return a structured JSON logger bound with component name."""
    if not _LOGGING_CONFIGURED:
        configure_structured_logging()
    return structlog.get_logger(name).bind(component=name)
