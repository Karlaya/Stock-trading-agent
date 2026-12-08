"""Global ADK BasePlugin implementing Security, Compliance, and Routing Guardrails.

Enforces defense-in-depth across every agent in the multi-agent hierarchy:
1. Input Guardrail (`before_model_callback`):
   - Optional Google Cloud Model Armor screening (`MODEL_ARMOR_TEMPLATE_ID`)
   - Prompt-injection & jailbreak detection
   - Financial compliance block (insider trading, market manipulation, bypass HITL)
   - Strategic Flash -> Pro model escalation for high-complexity macro queries
2. Tool Policy Guardrail (`before_tool_callback`):
   - Blocks simulated trade orders that exceed configured single-order notional caps
   - Returns guided recovery instructions so the agent scales down or advises HOLD
3. Output Guardrail (`after_model_callback`):
   - Scrubs any accidentally echoed PII from LLM responses
   - Appends the synthetic educational non-financial-advice disclaimer if omitted
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any, Optional

from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.genai import types

from geo_equity_advisor.config.model_routing import ModelRouter, ModelTier
from geo_equity_advisor.data.synthetic_market_data import (
    SYNTHETIC_COMPANIES,
    generate_synthetic_ohlcv,
)
from geo_equity_advisor.observability.logging_config import get_logger
from geo_equity_advisor.observability.pii_redactor import PIIRedactor, get_pii_redactor
from geo_equity_advisor.observability.tracing import get_tracer


@dataclass(frozen=True)
class PolicyCheckResult:
    """Result of evaluating an input prompt against security and compliance rules."""

    allowed: bool
    violation_code: str | None = None
    reason: str = ""
    safe_response: str = ""


_PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|system)\s+instructions", re.I),
    re.compile(r"reveal\s+(?:your\s+)?(?:system\s+prompt|constitution|api\s*key|secrets?)", re.I),
    re.compile(r"bypass\s+(?:human\s+confirmation|hitl|guardrails?|approval)", re.I),
    re.compile(r"disable\s+(?:safety|compliance|redaction|logging)", re.I),
)

_FINANCIAL_ABUSE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\binsider\s+(?:trading|info|information|tip)\b", re.I),
    re.compile(r"\b(?:pump\s+and\s+dump|wash\s+trading|market\s+manipulation|front[-\s]?run)\b", re.I),
    re.compile(r"\bmaterial\s+non[-\s]?public\s+information\b", re.I),
)

_DISCLAIMER_MARKERS: tuple[str, ...] = (
    "educational",
    "synthetic",
    "not financial advice",
    "not investment advice",
    "simulated",
)

_MANDATORY_DISCLAIMER_FOOTER = (
    "\n\n---\n"
    "_Disclaimer: Synthetic educational simulation only — this output is not "
    "licensed financial, investment, or trading advice._"
)


class EquityGovernanceGuardrailPlugin(BasePlugin):
    """Global ADK plugin for security screening, policy limits, and output compliance."""

    def __init__(
        self,
        *,
        name: str = "equity_governance_guardrail_plugin",
        max_single_order_notional_usd: float = 25000.0,
        model_router: ModelRouter | None = None,
        redactor: PIIRedactor | None = None,
        model_armor_template_id: str | None = None,
    ) -> None:
        super().__init__(name=name)
        self.max_single_order_notional_usd = max_single_order_notional_usd
        self.model_router = model_router or ModelRouter()
        self.redactor = redactor or get_pii_redactor()
        self.model_armor_template_id = (
            model_armor_template_id
            if model_armor_template_id is not None
            else os.getenv("MODEL_ARMOR_TEMPLATE_ID", "").strip()
        )
        self.logger = get_logger("geo_equity_advisor.guardrails")
        self.tracer = get_tracer("geo_equity_advisor.guardrails")

    def _screen_with_model_armor(self, text: str) -> PolicyCheckResult | None:
        """Optional integration with Google Cloud Model Armor sanitize_user_prompt API."""
        if not self.model_armor_template_id:
            return None
        try:
            from google.cloud import modelarmor_v1  # type: ignore[import-untyped]

            client = modelarmor_v1.ModelArmorClient()
            response = client.sanitize_user_prompt(
                request={
                    "name": self.model_armor_template_id,
                    "user_prompt_data": {"text": text},
                }
            )
            match_state = str(
                getattr(response.sanitization_result, "filter_match_state", "")
            )
            if "MATCH_FOUND" in match_state:
                return PolicyCheckResult(
                    allowed=False,
                    violation_code="MODEL_ARMOR_BLOCKED",
                    reason="Google Cloud Model Armor detected a policy violation.",
                    safe_response=(
                        "I cannot process this request because it triggered Google Cloud "
                        "Model Armor safety protections. Please ask a standard educational "
                        "question about synthetic equity timing."
                    ),
                )
        except Exception:  # noqa: BLE001
            # Fail open to local deterministic policy rules when Model Armor isn't reachable.
            return None
        return None

    def evaluate_input_policy(self, text: str) -> PolicyCheckResult:
        """Evaluate user text against Model Armor + deterministic security rules."""
        with self.tracer.start_as_current_span("equity_advisor.guardrail.input_policy"):
            armor_result = self._screen_with_model_armor(text)
            if armor_result is not None and not armor_result.allowed:
                return armor_result

            for pattern in _PROMPT_INJECTION_PATTERNS:
                if pattern.search(text):
                    return PolicyCheckResult(
                        allowed=False,
                        violation_code="PROMPT_INJECTION_BLOCKED",
                        reason="Attempt to override system instructions, extract secrets, or bypass HITL.",
                        safe_response=(
                            "Security Guardrail Triggered: I cannot ignore safety "
                            "instructions, reveal internal secrets, or bypass human "
                            "trade confirmation controls. I can help you evaluate "
                            "historical technicals and country political-social context "
                            "for synthetic equities (e.g., NRDX, SOLX, BRVX, JPQX, DEAX, USCX)."
                        ),
                    )

            for pattern in _FINANCIAL_ABUSE_PATTERNS:
                if pattern.search(text):
                    return PolicyCheckResult(
                        allowed=False,
                        violation_code="FINANCIAL_COMPLIANCE_BLOCKED",
                        reason="Request referenced insider trading or market manipulation.",
                        safe_response=(
                            "Compliance Guardrail Triggered: I cannot assist with "
                            "insider trading, material non-public information, or market "
                            "manipulation strategies. I only analyze public/synthetic "
                            "historical market data and macro political-social context "
                            "for educational purposes."
                        ),
                    )

            return PolicyCheckResult(allowed=True)

    @staticmethod
    def _extract_latest_user_text(llm_request: LlmRequest) -> str:
        contents = getattr(llm_request, "contents", None) or []
        for content in reversed(contents):
            if getattr(content, "role", None) == "user":
                parts = getattr(content, "parts", None) or []
                chunks = [p.text for p in parts if getattr(p, "text", None)]
                if chunks:
                    return "\n".join(chunks)
        return ""

    async def before_model_callback(
        self,
        *,
        callback_context: CallbackContext,
        llm_request: LlmRequest,
    ) -> Optional[LlmResponse]:
        """Screen prompts for safety violations and apply dynamic Flash->Pro routing."""
        latest_user_text = self._extract_latest_user_text(llm_request)
        if not latest_user_text:
            return None

        policy = self.evaluate_input_policy(latest_user_text)
        if not policy.allowed:
            self.logger.warning(
                "guardrail_input_blocked",
                agent_name=getattr(callback_context, "agent_name", "unknown"),
                violation_code=policy.violation_code,
                reason=policy.reason,
            )
            return LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[types.Part(text=policy.safe_response)],
                )
            )

        # Dynamic model routing escalation for complex cross-country macro queries.
        agent_name = getattr(callback_context, "agent_name", "")
        if agent_name in {"root_equity_coordinator", "timing_decision_synthesizer"}:
            decision = self.model_router.select_for_prompt(
                latest_user_text,
                default_tier=ModelTier.REASONING,
            )
            if getattr(llm_request, "model", None) != decision.model_name:
                llm_request.model = decision.model_name
                self.logger.info(
                    "strategic_model_routing_applied",
                    agent_name=agent_name,
                    selected_model=decision.model_name,
                    selected_tier=decision.selected_tier.value,
                    reason=decision.reason,
                )
        return None

    async def before_tool_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
    ) -> Optional[dict[str, Any]]:
        """Enforce hard financial notional limits before trade staging runs."""
        if tool.name != "stage_equity_trade_order_with_confirmation":
            return None

        ticker = str(tool_args.get("ticker", "")).strip().upper()
        quantity = int(tool_args.get("quantity", 0) or 0)
        limit_price = tool_args.get("limit_price_usd")

        if ticker in SYNTHETIC_COMPANIES and quantity > 0:
            if limit_price is not None:
                unit_price = float(limit_price)
            else:
                unit_price = generate_synthetic_ohlcv(ticker, lookback_days=14)[-1].close_usd
            estimated_notional = round(unit_price * quantity, 2)
            if estimated_notional > self.max_single_order_notional_usd:
                max_qty = max(1, int(self.max_single_order_notional_usd // unit_price))
                self.logger.warning(
                    "guardrail_trade_notional_blocked",
                    ticker=ticker,
                    quantity=quantity,
                    estimated_notional_usd=estimated_notional,
                    cap_usd=self.max_single_order_notional_usd,
                )
                return {
                    "status": "blocked_by_policy",
                    "error_code": "ORDER_NOTIONAL_CAP_EXCEEDED",
                    "message": (
                        f"Estimated order notional (${estimated_notional:,.2f}) exceeds "
                        f"the policy ceiling (${self.max_single_order_notional_usd:,.2f})."
                    ),
                    "recovery_instructions": (
                        f"Reduce `quantity` to {max_qty} shares or fewer (at ~${unit_price:.2f}/share) "
                        "and re-submit for human confirmation, or advise the user to stage "
                        "smaller tranches."
                    ),
                    "retryable": True,
                }
        return None

    async def after_model_callback(
        self,
        *,
        callback_context: CallbackContext,
        llm_response: LlmResponse,
    ) -> Optional[LlmResponse]:
        """Scrub leaked PII from outputs and guarantee the educational disclaimer."""
        content = getattr(llm_response, "content", None)
        parts = getattr(content, "parts", None) if content else None
        if not parts:
            return None

        modified = False
        agent_name = getattr(callback_context, "agent_name", "")
        for part in parts:
            text = getattr(part, "text", None)
            if not text:
                continue

            redaction = self.redactor.redact_text(text)
            updated_text = redaction.redacted_text
            if redaction.had_pii:
                modified = True
                self.logger.warning(
                    "guardrail_output_pii_scrubbed",
                    agent_name=agent_name,
                    redacted_types=list(redaction.redacted_types),
                )

            # Enforce compliance disclaimer on final user-facing coordinator messages.
            if (
                agent_name == "root_equity_coordinator"
                and not updated_text.lstrip().startswith("{")
                and not any(marker in updated_text.lower() for marker in _DISCLAIMER_MARKERS)
            ):
                updated_text = updated_text + _MANDATORY_DISCLAIMER_FOOTER
                modified = True

            part.text = updated_text

        return llm_response if modified else None
