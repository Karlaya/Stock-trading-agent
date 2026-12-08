"""Human-in-the-Loop (HITL) gated simulated trade order tool using ADK ToolConfirmation.

High-stakes financial actions NEVER execute autonomously:
1. On initial invocation (`tool_context.tool_confirmation is None`), the tool calls
   `tool_context.request_confirmation(hint=..., payload=...)` and pauses execution,
   returning `status="awaiting_human_confirmation"`.
2. Only after a human operator explicitly resumes with `confirmed=True` does the tool
   emit a simulated paper-trade receipt (`status="executed_simulated"`).
3. If the human declines (`confirmed=False`), execution is aborted cleanly with
   `status="rejected_by_human"`.
"""

from __future__ import annotations

import uuid
from typing import Any

from google.adk.tools.function_tool import FunctionTool
from google.adk.tools.tool_context import ToolContext
from pydantic import ValidationError

from geo_equity_advisor.data.synthetic_market_data import (
    SYNTHETIC_COMPANIES,
    generate_synthetic_ohlcv,
)
from geo_equity_advisor.schemas.models import (
    ToolRecoveryError,
    TradeOrderInput,
    TradeOrderOutput,
)


def stage_equity_trade_order_with_confirmation(
    ticker: str,
    side: str,
    quantity: int,
    rationale_summary: str,
    order_type: str = "LIMIT",
    limit_price_usd: float | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Stage a simulated paper-trade BUY or SELL order with mandatory Human-in-the-Loop confirmation.

    This is a HIGH-STAKES tool protected by explicit code-level human approval gates.
    Call it ONLY when the user explicitly asks to place or stage a simulated trade.
    The tool pauses execution via ADK `ToolContext.request_confirmation` and will not
    simulate execution until a human operator explicitly approves the exact trade ticket.

    Args:
        ticker: Uppercase equity symbol from the synthetic catalog (e.g., `"NRDX"`).
        side: Trade direction — strictly `"BUY"` or `"SELL"`.
        quantity: Positive integer number of shares (`1` to `10000`).
        rationale_summary: Concise justification referencing both historical technicals
            and country political-social context (10-500 characters).
        order_type: `"LIMIT"` (recommended default) or `"MARKET"`.
        limit_price_usd: Optional positive USD limit price; if omitted, defaults to the
            latest synthetic closing price.
        tool_context: ADK-injected runtime `ToolContext` carrying `tool_confirmation`
            state for pause-and-resume Human-in-the-Loop workflows.

    Returns:
        dict[str, Any]: Validated `TradeOrderOutput` (`awaiting_human_confirmation`,
        `executed_simulated`, or `rejected_by_human`) or `ToolRecoveryError` on invalid
        inputs.
    """
    supported = sorted(SYNTHETIC_COMPANIES.keys())
    try:
        validated = TradeOrderInput.model_validate(
            {
                "ticker": ticker,
                "side": side.strip().upper(),
                "quantity": quantity,
                "order_type": order_type.strip().upper(),
                "limit_price_usd": limit_price_usd,
                "rationale_summary": rationale_summary,
            }
        )
    except ValidationError as exc:
        return ToolRecoveryError(
            error_code="INVALID_TRADE_ORDER_PARAMS",
            message=f"Trade order arguments failed validation: {exc.errors()[0]['msg']}.",
            recovery_instructions=(
                "Ensure `ticker` is in `valid_options`, `side` is 'BUY' or 'SELL', "
                "`quantity` is between 1 and 10000, and `rationale_summary` has at least "
                "10 characters explaining historical + sociopolitical reasoning."
            ),
            valid_options=supported,
            retryable=True,
        ).model_dump(mode="json")

    if validated.ticker not in SYNTHETIC_COMPANIES:
        return ToolRecoveryError(
            error_code="TICKER_NOT_FOUND",
            message=f"Cannot stage simulated trade for unknown ticker '{validated.ticker}'.",
            recovery_instructions=(
                "Call `list_supported_synthetic_equities` and confirm a supported ticker "
                "from `valid_options` with the user before staging a paper trade."
            ),
            valid_options=supported,
            retryable=True,
        ).model_dump(mode="json")

    latest_px = generate_synthetic_ohlcv(validated.ticker, lookback_days=14)[-1].close_usd
    exec_price = (
        round(validated.limit_price_usd, 2)
        if validated.limit_price_usd is not None
        else latest_px
    )
    estimated_notional = round(exec_price * validated.quantity, 2)
    order_id = f"SIM-{validated.ticker}-{uuid.uuid4().hex[:8].upper()}"

    confirmation_payload = {
        "order_id": order_id,
        "ticker": validated.ticker,
        "company_name": SYNTHETIC_COMPANIES[validated.ticker]["company_name"],
        "country": SYNTHETIC_COMPANIES[validated.ticker]["country_name"],
        "side": validated.side,
        "quantity": validated.quantity,
        "order_type": validated.order_type,
        "estimated_price_usd": exec_price,
        "estimated_notional_usd": estimated_notional,
        "rationale_summary": validated.rationale_summary,
    }

    # --- HUMAN-IN-THE-LOOP EXPLICIT CODE STOP ---
    confirmation = getattr(tool_context, "tool_confirmation", None) if tool_context else None
    if confirmation is None:
        hint = (
            f"HUMAN APPROVAL REQUIRED: Confirm simulated {validated.side} order for "
            f"{validated.quantity} shares of {validated.ticker} at ${exec_price:.2f} "
            f"(estimated notional ${estimated_notional:,.2f})? "
            f"Rationale: {validated.rationale_summary}"
        )
        if tool_context is not None and hasattr(tool_context, "request_confirmation"):
            tool_context.request_confirmation(
                hint=hint,
                payload=confirmation_payload,
            )
        return TradeOrderOutput(
            status="awaiting_human_confirmation",
            order_id=order_id,
            ticker=validated.ticker,
            side=validated.side,
            quantity=validated.quantity,
            estimated_price_usd=exec_price,
            estimated_notional_usd=estimated_notional,
            human_confirmed=False,
            confirmation_message=hint,
        ).model_dump(mode="json")

    if not getattr(confirmation, "confirmed", False):
        return TradeOrderOutput(
            status="rejected_by_human",
            order_id=order_id,
            ticker=validated.ticker,
            side=validated.side,
            quantity=validated.quantity,
            estimated_price_usd=exec_price,
            estimated_notional_usd=estimated_notional,
            human_confirmed=False,
            confirmation_message=(
                f"Simulated {validated.side} order for {validated.quantity} shares of "
                f"{validated.ticker} was canceled because the human reviewer declined."
            ),
        ).model_dump(mode="json")

    # Human explicitly approved — record simulated paper trade.
    return TradeOrderOutput(
        status="executed_simulated",
        order_id=order_id,
        ticker=validated.ticker,
        side=validated.side,
        quantity=validated.quantity,
        estimated_price_usd=exec_price,
        estimated_notional_usd=estimated_notional,
        human_confirmed=True,
        confirmation_message=(
            f"Human confirmation received. Simulated paper {validated.side} order "
            f"{order_id} recorded for {validated.quantity} shares of {validated.ticker} "
            f"at ${exec_price:.2f} (${estimated_notional:,.2f} notional)."
        ),
    ).model_dump(mode="json")


def build_trade_execution_function_tool() -> FunctionTool:
    """Wrap the trade staging function in an ADK FunctionTool with require_confirmation=True."""
    return FunctionTool(
        func=stage_equity_trade_order_with_confirmation,
        require_confirmation=True,
    )
