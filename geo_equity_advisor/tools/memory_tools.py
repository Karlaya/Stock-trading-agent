"""Persistent investor memory retrieval and non-blocking async save tools."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from geo_equity_advisor.memory.async_memory import get_async_memory_consolidator
from geo_equity_advisor.memory.vector_store import get_vector_memory_store
from geo_equity_advisor.schemas.models import (
    InvestorProfileInput,
    InvestorProfileOutput,
    SaveMemoryInput,
    SaveMemoryOutput,
    ToolRecoveryError,
)


def retrieve_investor_risk_profile_from_memory(
    investor_id: str = "default_demo_investor",
    query: str = "risk tolerance preferred regions watched tickers",
) -> dict[str, Any]:
    """Retrieve persistent investor risk preferences and semantically relevant past notes.

    Queries the persistent SQLite vector memory store (backed by Vertex AI Memory Bank
    in cloud deployments) so timing recommendations respect the user's risk tolerance
    and past equity evaluations across separate sessions.

    Args:
        investor_id: Synthetic non-PII investor identifier (e.g., `"default_demo_investor"`).
            Never supply emails, SSNs, or personal names.
        query: Natural-language semantic search query describing what past context to
            recall (e.g., `"risk tolerance and Mexico exposure"`).

    Returns:
        dict[str, Any]: Validated `InvestorProfileOutput` dictionary (`status="success"`)
        containing `risk_tolerance`, `preferred_horizon`, `max_single_order_usd`, and
        `recalled_memories` — or `ToolRecoveryError` (`status="error"`) on invalid inputs.
    """
    try:
        validated = InvestorProfileInput.model_validate(
            {"investor_id": investor_id, "query": query}
        )
    except ValidationError as exc:
        return ToolRecoveryError(
            error_code="INVALID_MEMORY_LOOKUP_ARGS",
            message=f"Memory retrieval arguments failed validation: {exc.errors()[0]['msg']}.",
            recovery_instructions=(
                "Use a synthetic `investor_id` (3-64 chars, e.g., 'default_demo_investor') "
                "and a descriptive semantic `query` (3-200 chars), then retry."
            ),
            valid_options=["default_demo_investor"],
            retryable=True,
        ).model_dump(mode="json")

    store = get_vector_memory_store()
    profile = store.get_investor_profile(validated.investor_id)
    matches = store.search_memories(
        investor_id=validated.investor_id,
        query=validated.query,
        top_k=5,
    )

    output = InvestorProfileOutput(
        investor_id=profile["investor_id"],
        risk_tolerance=profile["risk_tolerance"],
        preferred_horizon=profile["preferred_horizon"],
        max_single_order_usd=float(profile["max_single_order_usd"]),
        recalled_memories=[
            {
                "memory_id": m.memory_id,
                "category": m.category,
                "ticker": m.ticker,
                "content": m.content,
                "similarity_score": m.similarity_score,
                "created_at_utc": m.created_at_utc,
            }
            for m in matches
        ],
    )
    return output.model_dump(mode="json")


def save_investor_preference_async(
    content: str,
    category: str = "EQUITY_DECISION",
    investor_id: str = "default_demo_investor",
    ticker: str | None = None,
) -> dict[str, Any]:
    """Enqueue a non-blocking asynchronous memory consolidation task with PII scrubbing.

    Schedules embedding and persistence on the background `AsyncMemoryConsolidator`
    worker so the agent responds immediately without blocking the user interface. All
    content is automatically scrubbed by `PIIRedactor` before storage.

    Args:
        content: Concise note, risk preference, or equity decision summary to persist
            (5 to 1000 characters).
        category: Memory classification; must be one of `"RISK_PREFERENCE"`,
            `"WATCHLIST"`, `"EQUITY_DECISION"`, or `"MACRO_NOTE"`.
        investor_id: Synthetic investor ID (default: `"default_demo_investor"`).
        ticker: Optional uppercase ticker symbol associated with this memory.

    Returns:
        dict[str, Any]: Validated `SaveMemoryOutput` dictionary (`status="queued_async"`)
        or a guided `ToolRecoveryError` (`status="error"`).
    """
    valid_categories = ["RISK_PREFERENCE", "WATCHLIST", "EQUITY_DECISION", "MACRO_NOTE"]
    try:
        validated = SaveMemoryInput.model_validate(
            {
                "investor_id": investor_id,
                "category": category.strip().upper(),
                "content": content,
                "ticker": ticker.strip().upper() if ticker else None,
            }
        )
    except ValidationError as exc:
        return ToolRecoveryError(
            error_code="INVALID_MEMORY_SAVE_ARGS",
            message=f"Memory save payload failed validation: {exc.errors()[0]['msg']}.",
            recovery_instructions=(
                "Pass a valid `category` from `valid_options` and concise `content` "
                "(5-1000 characters), then retry `save_investor_preference_async`."
            ),
            valid_options=valid_categories,
            retryable=True,
        ).model_dump(mode="json")

    consolidator = get_async_memory_consolidator()
    task_id, pii_scrubbed = consolidator.enqueue_memory_write(
        investor_id=validated.investor_id,
        category=validated.category,
        content=validated.content,
        ticker=validated.ticker,
    )
    output = SaveMemoryOutput(
        task_id=task_id,
        investor_id=validated.investor_id,
        category=validated.category,
        pii_scrubbed=pii_scrubbed,
        message=(
            "Memory consolidation scheduled asynchronously in background worker "
            "(non-blocking)."
        ),
    )
    return output.model_dump(mode="json")
