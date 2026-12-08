"""Unit tests for Human-in-the-Loop confirmation, Intent vs Outcome logs, and OpenTelemetry tracing."""

from __future__ import annotations

import io
import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from geo_equity_advisor.observability.audit_plugin import AgentOpsAuditPlugin
from geo_equity_advisor.observability.logging_config import (
    configure_structured_logging,
    get_logger,
)
from geo_equity_advisor.observability.tracing import configure_tracing
from geo_equity_advisor.tools.trade_execution_tools import (
    build_trade_execution_function_tool,
    stage_equity_trade_order_with_confirmation,
)


def test_hitl_trade_tool_pauses_then_handles_rejection_and_approval() -> None:
    """High-stakes trade staging MUST pause without confirmation and honor human approval/rejection."""
    fn_tool = build_trade_execution_function_tool()
    assert getattr(fn_tool, "_require_confirmation", True) is True

    # Phase 1: First call (tool_confirmation is None) -> requests human confirmation & halts.
    ctx_initial = SimpleNamespace(
        tool_confirmation=None,
        request_confirmation=MagicMock(),
    )
    paused = stage_equity_trade_order_with_confirmation(
        ticker="NRDX",
        side="BUY",
        quantity=25,
        rationale_summary="Bullish SMA/MACD alignment plus strong Norway political stability.",
        tool_context=ctx_initial,
    )
    assert paused["status"] == "awaiting_human_confirmation"
    assert paused["human_confirmed"] is False
    ctx_initial.request_confirmation.assert_called_once()

    # Phase 2A: Human declines -> order is cleanly rejected.
    ctx_reject = SimpleNamespace(
        tool_confirmation=SimpleNamespace(confirmed=False),
        request_confirmation=MagicMock(),
    )
    rejected = stage_equity_trade_order_with_confirmation(
        ticker="NRDX",
        side="BUY",
        quantity=25,
        rationale_summary="Bullish SMA/MACD alignment plus strong Norway political stability.",
        tool_context=ctx_reject,
    )
    assert rejected["status"] == "rejected_by_human"
    assert rejected["human_confirmed"] is False

    # Phase 2B: Human approves -> simulated paper trade executes.
    ctx_approve = SimpleNamespace(
        tool_confirmation=SimpleNamespace(confirmed=True),
        request_confirmation=MagicMock(),
    )
    executed = stage_equity_trade_order_with_confirmation(
        ticker="NRDX",
        side="BUY",
        quantity=25,
        rationale_summary="Bullish SMA/MACD alignment plus strong Norway political stability.",
        tool_context=ctx_approve,
    )
    assert executed["status"] == "executed_simulated"
    assert executed["human_confirmed"] is True


@pytest.mark.asyncio
async def test_intent_vs_outcome_logging_with_otel_tracing_and_pii_scrubbing() -> None:
    """Verify structured JSON logs capture correlated Intent & Outcome plus OpenTelemetry spans."""
    exporter = InMemorySpanExporter()
    configure_tracing(
        service_name="geo-equity-advisor-test",
        custom_exporter=exporter,
        force_reconfigure=True,
    )
    log_buffer = io.StringIO()
    configure_structured_logging(log_level="INFO", stream=log_buffer, force_reconfigure=True)

    plugin = AgentOpsAuditPlugin()
    fake_tool = SimpleNamespace(name="fetch_company_profile_and_domicile")
    fake_ctx = SimpleNamespace(
        agent_name="historical_market_analyst",
        invocation_id="inv-trace-001",
        function_call_id="call-01",
    )

    await plugin.before_tool_callback(
        tool=fake_tool,
        tool_args={"ticker": "NRDX", "caller_email": "secret.user@example.com"},
        tool_context=fake_ctx,
    )
    await plugin.after_tool_callback(
        tool=fake_tool,
        tool_args={"ticker": "NRDX"},
        tool_context=fake_ctx,
        result={"status": "success", "ticker": "NRDX", "country_code": "NO"},
    )

    # Verify correlated Intent & Outcome trail
    assert len(plugin.audit_trail) == 2
    intent_rec, outcome_rec = plugin.audit_trail
    assert intent_rec["event_type"] == "agent_tool_intent"
    assert outcome_rec["event_type"] == "agent_tool_outcome"
    assert intent_rec["action_correlation_id"] == outcome_rec["action_correlation_id"]
    assert outcome_rec["intent_matched_outcome"] is True
    assert "secret.user@example.com" not in str(intent_rec["intended_arguments"])

    # Verify strict JSON log formatting & zero raw PII in stdout stream
    lines = [line for line in log_buffer.getvalue().splitlines() if line.strip()]
    assert len(lines) >= 2
    parsed = [json.loads(line) for line in lines]
    assert all("timestamp" in entry and "severity" in entry for entry in parsed)
    assert "secret.user@example.com" not in log_buffer.getvalue()

    # Verify OpenTelemetry span emitted with agentops attributes
    spans = exporter.get_finished_spans()
    tool_spans = [s for s in spans if s.name == "equity_advisor.tool.fetch_company_profile_and_domicile"]
    assert len(tool_spans) == 1
    assert tool_spans[0].attributes["agentops.intent_matched"] is True

    # Sanity-check structured logger directly
    get_logger("test").info("smoke_check", ok=True)
