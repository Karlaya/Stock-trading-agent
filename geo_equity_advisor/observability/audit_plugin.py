"""ADK BasePlugin capturing Intent vs. Outcome telemetry with OpenTelemetry spans.

Explicitly pairs every agent action with two correlated structured JSON records:
1. INTENT  (`before_tool_callback` / `before_model_callback`): What the agent
   intends to execute (tool name, sanitized arguments, target model, agent name).
2. OUTCOME (`after_tool_callback` / `after_model_callback` / `on_tool_error_callback`):
   What actually occurred (status, duration_ms, error code, whether outcome
   fulfilled intent), linked via `action_correlation_id` and OpenTelemetry spans.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any, Optional

from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from opentelemetry.trace import Span, Status, StatusCode

from geo_equity_advisor.observability.logging_config import get_logger
from geo_equity_advisor.observability.pii_redactor import PIIRedactor, get_pii_redactor
from geo_equity_advisor.observability.tracing import get_tracer


@dataclass
class _PendingAction:
    correlation_id: str
    started_monotonic: float
    intended_action: str
    span: Span


class AgentOpsAuditPlugin(BasePlugin):
    """Global ADK plugin recording Intent vs. Outcome logs and linked OTel spans."""

    def __init__(
        self,
        *,
        name: str = "agentops_intent_outcome_audit_plugin",
        redactor: PIIRedactor | None = None,
    ) -> None:
        super().__init__(name=name)
        self.logger = get_logger("geo_equity_advisor.audit")
        self.tracer = get_tracer("geo_equity_advisor.audit")
        self.redactor = redactor or get_pii_redactor()
        self._pending_tools: dict[str, _PendingAction] = {}
        self._pending_models: dict[str, _PendingAction] = {}
        self.audit_trail: list[dict[str, Any]] = []

    def _tool_key(self, tool: BaseTool, tool_context: ToolContext) -> str:
        invocation_id = getattr(tool_context, "invocation_id", "unknown")
        call_id = getattr(tool_context, "function_call_id", None) or tool.name
        return f"{invocation_id}:{tool.name}:{call_id}"

    def _model_key(self, callback_context: CallbackContext) -> str:
        invocation_id = getattr(callback_context, "invocation_id", "unknown")
        agent_name = getattr(callback_context, "agent_name", "unknown")
        return f"{invocation_id}:{agent_name}"

    async def before_model_callback(
        self,
        *,
        callback_context: CallbackContext,
        llm_request: LlmRequest,
    ) -> Optional[LlmResponse]:
        """Record LLM reasoning INTENT before dispatching to Gemini."""
        correlation_id = f"mdl-{uuid.uuid4().hex[:12]}"
        agent_name = getattr(callback_context, "agent_name", "unknown")
        target_model = getattr(llm_request, "model", None) or "configured_agent_model"

        span = self.tracer.start_span(
            f"equity_advisor.model.{agent_name}",
            attributes={
                "gen_ai.agent.name": agent_name,
                "gen_ai.request.model": str(target_model),
                "agentops.correlation_id": correlation_id,
                "agentops.phase": "intent",
            },
        )
        key = self._model_key(callback_context)
        self._pending_models[key] = _PendingAction(
            correlation_id=correlation_id,
            started_monotonic=time.monotonic(),
            intended_action=f"invoke_model:{target_model}",
            span=span,
        )

        record = {
            "event_type": "agent_model_intent",
            "action_correlation_id": correlation_id,
            "agent_name": agent_name,
            "intended_model": str(target_model),
            "message_count": len(getattr(llm_request, "contents", []) or []),
        }
        self.audit_trail.append(record)
        self.logger.info("agent_model_intent", **record)
        return None

    async def after_model_callback(
        self,
        *,
        callback_context: CallbackContext,
        llm_response: LlmResponse,
    ) -> Optional[LlmResponse]:
        """Record LLM reasoning OUTCOME after Gemini responds."""
        key = self._model_key(callback_context)
        pending = self._pending_models.pop(key, None)
        duration_ms = (
            round((time.monotonic() - pending.started_monotonic) * 1000, 2)
            if pending
            else 0.0
        )
        correlation_id = pending.correlation_id if pending else f"mdl-{uuid.uuid4().hex[:12]}"
        agent_name = getattr(callback_context, "agent_name", "unknown")

        error_code = getattr(llm_response, "error_code", None)
        outcome_status = "error" if error_code else "success"
        if pending is not None:
            pending.span.set_attribute("agentops.outcome_status", outcome_status)
            pending.span.set_attribute("agentops.duration_ms", duration_ms)
            if error_code:
                pending.span.set_status(Status(StatusCode.ERROR, str(error_code)))
            pending.span.end()

        record = {
            "event_type": "agent_model_outcome",
            "action_correlation_id": correlation_id,
            "agent_name": agent_name,
            "intended_action": pending.intended_action if pending else "invoke_model",
            "actual_outcome_status": outcome_status,
            "intent_matched_outcome": error_code is None,
            "duration_ms": duration_ms,
            "error_code": error_code,
        }
        self.audit_trail.append(record)
        self.logger.info("agent_model_outcome", **record)
        return None

    async def before_tool_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
    ) -> Optional[dict[str, Any]]:
        """Explicitly log tool INTENT (sanitized args + span) prior to execution."""
        correlation_id = f"tl-{uuid.uuid4().hex[:12]}"
        agent_name = getattr(tool_context, "agent_name", "unknown")
        safe_args = self.redactor.redact_value(tool_args)

        span = self.tracer.start_span(
            f"equity_advisor.tool.{tool.name}",
            attributes={
                "gen_ai.tool.name": tool.name,
                "gen_ai.agent.name": agent_name,
                "agentops.correlation_id": correlation_id,
                "agentops.phase": "intent",
            },
        )
        key = self._tool_key(tool, tool_context)
        self._pending_tools[key] = _PendingAction(
            correlation_id=correlation_id,
            started_monotonic=time.monotonic(),
            intended_action=f"call_tool:{tool.name}",
            span=span,
        )

        record = {
            "event_type": "agent_tool_intent",
            "action_correlation_id": correlation_id,
            "agent_name": agent_name,
            "intended_tool": tool.name,
            "intended_arguments": safe_args,
        }
        self.audit_trail.append(record)
        self.logger.info("agent_tool_intent", **record)
        return None

    async def after_tool_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
        result: dict[str, Any],
    ) -> Optional[dict[str, Any]]:
        """Explicitly log tool OUTCOME and compare against recorded INTENT."""
        key = self._tool_key(tool, tool_context)
        pending = self._pending_tools.pop(key, None)
        duration_ms = (
            round((time.monotonic() - pending.started_monotonic) * 1000, 2)
            if pending
            else 0.0
        )
        correlation_id = pending.correlation_id if pending else f"tl-{uuid.uuid4().hex[:12]}"
        agent_name = getattr(tool_context, "agent_name", "unknown")

        safe_result = self.redactor.redact_value(result)
        actual_status = (
            safe_result.get("status", "success")
            if isinstance(safe_result, dict)
            else "success"
        )
        intent_matched = actual_status in {
            "success",
            "queued_async",
            "executed_simulated",
            "awaiting_human_confirmation",
        }

        if pending is not None:
            pending.span.set_attribute("agentops.outcome_status", str(actual_status))
            pending.span.set_attribute("agentops.intent_matched", intent_matched)
            pending.span.set_attribute("agentops.duration_ms", duration_ms)
            if not intent_matched:
                pending.span.set_status(Status(StatusCode.ERROR, str(actual_status)))
            pending.span.end()

        record = {
            "event_type": "agent_tool_outcome",
            "action_correlation_id": correlation_id,
            "agent_name": agent_name,
            "intended_tool": tool.name,
            "actual_outcome_status": actual_status,
            "intent_matched_outcome": intent_matched,
            "duration_ms": duration_ms,
            "error_code": (
                safe_result.get("error_code") if isinstance(safe_result, dict) else None
            ),
        }
        self.audit_trail.append(record)
        self.logger.info("agent_tool_outcome", **record)
        return None

    async def on_tool_error_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
        error: Exception,
    ) -> Optional[dict[str, Any]]:
        """Capture unexpected tool exceptions as structured guided recovery payloads."""
        key = self._tool_key(tool, tool_context)
        pending = self._pending_tools.pop(key, None)
        duration_ms = (
            round((time.monotonic() - pending.started_monotonic) * 1000, 2)
            if pending
            else 0.0
        )
        correlation_id = pending.correlation_id if pending else f"tl-{uuid.uuid4().hex[:12]}"
        agent_name = getattr(tool_context, "agent_name", "unknown")
        safe_error = self.redactor.redact_text(str(error)).redacted_text

        if pending is not None:
            pending.span.record_exception(error)
            pending.span.set_status(Status(StatusCode.ERROR, safe_error))
            pending.span.end()

        record = {
            "event_type": "agent_tool_outcome",
            "action_correlation_id": correlation_id,
            "agent_name": agent_name,
            "intended_tool": tool.name,
            "actual_outcome_status": "exception",
            "intent_matched_outcome": False,
            "duration_ms": duration_ms,
            "error_code": type(error).__name__,
            "error_message": safe_error,
        }
        self.audit_trail.append(record)
        self.logger.error("agent_tool_exception", **record)

        # Return guided recovery instructions instead of crashing the agent turn.
        return {
            "status": "error",
            "error_code": "UNEXPECTED_TOOL_EXCEPTION",
            "message": f"Tool '{tool.name}' encountered an error: {safe_error}",
            "recovery_instructions": (
                "Verify all parameter names and types against the tool schema, or call "
                "`list_supported_synthetic_equities` to inspect valid catalog options "
                "before retrying."
            ),
            "retryable": True,
        }
