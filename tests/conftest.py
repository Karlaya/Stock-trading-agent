"""Pytest fixtures isolating SQLite state, async memory, and OpenTelemetry spans."""

from __future__ import annotations

from pathlib import Path

import pytest

from geo_equity_advisor.memory.async_memory import AsyncMemoryConsolidator
from geo_equity_advisor.memory.vector_store import PersistentVectorMemoryStore


@pytest.fixture()
def temp_vector_store(tmp_path: Path) -> PersistentVectorMemoryStore:
    """Create an isolated persistent SQLite vector store per test."""
    db_file = tmp_path / "test_vector_memory.db"
    return PersistentVectorMemoryStore(db_path=str(db_file))


@pytest.fixture()
async def temp_async_consolidator(
    temp_vector_store: PersistentVectorMemoryStore,
) -> AsyncMemoryConsolidator:
    """Create and cleanly tear down an AsyncMemoryConsolidator worker."""
    consolidator = AsyncMemoryConsolidator(vector_store=temp_vector_store)
    yield consolidator
    await consolidator.shutdown()
