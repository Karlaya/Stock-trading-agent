"""Unit tests for Category 2: Context & Memory (persistence, compaction, async consolidation)."""

from __future__ import annotations

from pathlib import Path

import pytest

from geo_equity_advisor.config.settings import AppSettings
from geo_equity_advisor.memory.async_memory import AsyncMemoryConsolidator
from geo_equity_advisor.memory.compaction import (
    SlidingWindowCompactionManager,
    build_context_cache_config,
    build_events_compaction_config,
)
from geo_equity_advisor.memory.vector_store import PersistentVectorMemoryStore


def test_persistent_vector_store_survives_restarts_and_scrubs_pii(tmp_path: Path) -> None:
    """Verify persistent SQLite vector storage, semantic recall, and PII redaction on write."""
    db_path = str(tmp_path / "persistent_vec.db")
    store_session_1 = PersistentVectorMemoryStore(db_path=db_path)
    store_session_1.upsert_investor_profile(
        "investor_alpha",
        risk_tolerance="CONSERVATIVE",
        preferred_horizon="12-24 months",
        max_single_order_usd=15000.0,
    )
    store_session_1.add_memory(
        investor_id="investor_alpha",
        category="MACRO_NOTE",
        ticker="SOLX",
        content=(
            "Avoid Mexico tariff exposure before elections; note from "
            "user@example.com about SOLX risk."
        ),
    )
    store_session_1.add_memory(
        investor_id="investor_alpha",
        category="WATCHLIST",
        ticker="NRDX",
        content="Interested in Norway renewable offshore wind dividend stability.",
    )

    # Simulate fresh process restart opening the same SQLite database.
    store_session_2 = PersistentVectorMemoryStore(db_path=db_path)
    profile = store_session_2.get_investor_profile("investor_alpha")
    assert profile["risk_tolerance"] == "CONSERVATIVE"
    assert profile["max_single_order_usd"] == 15000.0

    results = store_session_2.search_memories(
        investor_id="investor_alpha",
        query="Mexico election tariff SOLX risk",
        top_k=2,
    )
    assert len(results) == 2
    assert results[0].ticker == "SOLX"
    assert "user@example.com" not in results[0].content
    assert "[REDACTED_EMAIL_ADDRESS]" in results[0].content


@pytest.mark.asyncio
async def test_async_memory_consolidator_enqueues_non_blocking_and_flushes(
    temp_async_consolidator: AsyncMemoryConsolidator,
    temp_vector_store: PersistentVectorMemoryStore,
) -> None:
    """Verify background asyncio memory writes persist after non-blocking enqueue."""
    task_id, had_pii = temp_async_consolidator.enqueue_memory_write(
        investor_id="investor_async_01",
        category="RISK_PREFERENCE",
        content="I prefer conservative positioning and avoid SSN 123-45-6789 leaks.",
    )
    assert task_id.startswith("memjob-")
    assert had_pii is True

    await temp_async_consolidator.flush(timeout_seconds=3.0)
    assert temp_async_consolidator.completed_count == 1
    assert temp_async_consolidator.failed_count == 0

    profile = temp_vector_store.get_investor_profile("investor_async_01")
    assert profile["risk_tolerance"] == "CONSERVATIVE"

    recalled = temp_vector_store.search_memories(
        investor_id="investor_async_01",
        query="conservative positioning",
        top_k=1,
    )
    assert len(recalled) == 1
    assert "123-45-6789" not in recalled[0].content


def test_history_compaction_reduces_token_footprint_and_builds_adk_configs() -> None:
    """Verify sliding-window summarization plus ADK EventsCompactionConfig & ContextCacheConfig."""
    settings = AppSettings(
        compaction_interval=4,
        compaction_overlap_size=1,
        context_cache_min_tokens=2048,
        context_cache_ttl_seconds=1800,
    )
    adk_compaction = build_events_compaction_config(settings)
    assert adk_compaction.compaction_interval == 4
    assert adk_compaction.overlap_size == 1

    adk_cache = build_context_cache_config(settings)
    assert adk_cache.min_tokens == 2048
    assert adk_cache.ttl_seconds == 1800

    manager = SlidingWindowCompactionManager(max_token_budget=120, recent_turn_window=2)
    long_history = [
        {"role": "user", "content": f"Turn {i}: Analyze historical SMA, RSI, MACD and country political context for NRDX " * 4}
        for i in range(1, 9)
    ]
    result = manager.compact(long_history)
    assert result.compacted_message_count == 6
    assert result.retained_message_count == 2
    assert result.summary_text is not None
    assert "[COMPACTED CONVERSATION SUMMARY]" in result.summary_text
    assert result.estimated_tokens_after < result.estimated_tokens_before
