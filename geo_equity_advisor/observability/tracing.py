"""Distributed OpenTelemetry tracing for multi-agent and tool spans.

Integrates seamlessly with ADK's built-in OpenTelemetry GenAI instrumentation
(`gen_ai.*` spans) and supports exporting traces to:
- Google Cloud Trace (`OTEL_EXPORTER=cloud_trace`)
- OTLP Collector (`OTEL_EXPORTER=otlp`, e.g., Grafana Tempo / SigNoz / Cloud Trace OTLP)
- Local console or in-memory span processor for development and automated tests.
"""

from __future__ import annotations

import os
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
)

_TRACING_CONFIGURED = False


def configure_tracing(
    *,
    service_name: str | None = None,
    exporter_mode: str | None = None,
    custom_exporter: SpanExporter | None = None,
    force_reconfigure: bool = False,
) -> TracerProvider:
    """Initialize and register the global OpenTelemetry TracerProvider."""
    global _TRACING_CONFIGURED

    current = trace.get_tracer_provider()
    if isinstance(current, TracerProvider):
        if custom_exporter is not None:
            current.add_span_processor(SimpleSpanProcessor(custom_exporter))
        _TRACING_CONFIGURED = True
        return current

    if _TRACING_CONFIGURED and not force_reconfigure and custom_exporter is None:
        return current  # type: ignore[return-value]

    resolved_service = service_name or os.getenv(
        "OTEL_SERVICE_NAME", "geo-equity-advisor-agent"
    )
    resolved_mode = (exporter_mode or os.getenv("OTEL_EXPORTER", "none")).lower()

    resource = Resource.create(
        {
            "service.name": resolved_service,
            "service.version": "1.0.0",
            "deployment.environment": os.getenv("ENVIRONMENT", "development"),
        }
    )
    provider = TracerProvider(resource=resource)

    if custom_exporter is not None:
        provider.add_span_processor(SimpleSpanProcessor(custom_exporter))
    elif resolved_mode == "cloud_trace":
        try:
            from opentelemetry.exporter.cloud_trace import (  # type: ignore[import-untyped]
                CloudTraceSpanExporter,
            )

            provider.add_span_processor(BatchSpanProcessor(CloudTraceSpanExporter()))
        except ImportError:
            provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    elif resolved_mode == "otlp":
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter,
            )

            endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
            exporter = (
                OTLPSpanExporter(endpoint=endpoint) if endpoint else OTLPSpanExporter()
            )
            provider.add_span_processor(BatchSpanProcessor(exporter))
        except ImportError:
            provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    elif resolved_mode == "console":
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

    trace.set_tracer_provider(provider)
    _TRACING_CONFIGURED = True
    return provider


def get_tracer(instrumentation_name: str = "geo_equity_advisor") -> trace.Tracer:
    """Return an OpenTelemetry Tracer bound to the active provider."""
    return trace.get_tracer(instrumentation_name, "1.0.0")


def get_current_trace_context() -> dict[str, Any]:
    """Return active OpenTelemetry trace_id and span_id formatted for JSON logs."""
    span = trace.get_current_span()
    span_ctx = span.get_span_context() if span is not None else None
    if span_ctx is None or not span_ctx.is_valid:
        return {"trace_id": None, "span_id": None}
    return {
        "trace_id": f"{span_ctx.trace_id:032x}",
        "span_id": f"{span_ctx.span_id:016x}",
    }
