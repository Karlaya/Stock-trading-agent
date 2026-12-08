"""Non-blocking asynchronous memory consolidation worker and ADK plugin.

Offloads expensive memory extraction, PII scrubbing, embedding, and Memory Bank /
vector-store writes onto a background `asyncio` task queue so user-facing turns
never block waiting on persistence or consolidation.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass
from typing import Any

from google.adk.agents.invocation_context import InvocationContext
from google.adk.plugins.base_plugin import BasePlugin

from geo_equity_advisor.memory.vector_store import (
    PersistentVectorMemoryStore,
    get_vector_memory_store,
)
from geo_equity_advisor.observability.logging_config import get_logger
from geo_equity_advisor.observability.pii_redactor import PIIRedactor, get_pii_redactor
from geo_equity_advisor.observability.tracing import get_tracer


@dataclass(frozen=True)
class MemoryConsolidationJob:
    """Single queued asynchronous memory write task."""

    task_id: str
    investor_id: str
    category: str
    content: str
    ticker: str | None = None


class AsyncMemoryConsolidator:
    """Background asyncio worker draining memory writes without blocking UI responses."""

    def __init__(
        self,
        vector_store: PersistentVectorMemoryStore | None = None,
        *,
        redactor: PIIRedactor | None = None,
        max_queue_size: int = 256,
    ) -> None:
        self.vector_store = vector_store or get_vector_memory_store()
        self.redactor = redactor or get_pii_redactor()
        self.max_queue_size = max_queue_size
        self.logger = get_logger("geo_equity_advisor.async_memory")
        self.tracer = get_tracer("geo_equity_advisor.async_memory")
        self._queue: asyncio.Queue[MemoryConsolidationJob] | None = None
        self._worker_task: asyncio.Task[None] | None = None
        self.completed_count: int = 0
        self.failed_count: int = 0

    def _ensure_worker_running(self) -> asyncio.Queue[MemoryConsolidationJob]:
        if self._queue is None:
            self._queue = asyncio.Queue(maxsize=self.max_queue_size)
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(
                self._worker_loop(), name="geo-equity-async-memory-worker"
            )
        return self._queue

    def enqueue_memory_write(
        self,
        *,
        investor_id: str,
        category: str,
        content: str,
        ticker: str | None = None,
    ) -> tuple[str, bool]:
        """Schedule a PII-scrubbed memory write asynchronously without blocking."""
        redaction = self.redactor.redact_text(content)
        task_id = f"memjob-{uuid.uuid4().hex[:10]}"
        job = MemoryConsolidationJob(
            task_id=task_id,
            investor_id=investor_id,
            category=category,
            content=redaction.redacted_text,
            ticker=ticker,
        )

        try:
            asyncio.get_running_loop()
            queue = self._ensure_worker_running()
            queue.put_nowait(job)
            self.logger.info(
                "async_memory_job_enqueued",
                task_id=task_id,
                investor_id=investor_id,
                category=category,
                pii_scrubbed=redaction.had_pii,
                queue_depth=queue.qsize(),
            )
        except RuntimeError:
            # Fallback if invoked outside an active asyncio event loop (sync CLI call).
            self._persist_job_sync(job)

        return task_id, redaction.had_pii

    def _persist_job_sync(self, job: MemoryConsolidationJob) -> None:
        with self.tracer.start_as_current_span("equity_advisor.memory.consolidate"):
            self.vector_store.add_memory(
                investor_id=job.investor_id,
                category=job.category,
                content=job.content,
                ticker=job.ticker,
            )
            self.completed_count += 1

    async def _worker_loop(self) -> None:
        assert self._queue is not None
        while True:
            job = await self._queue.get()
            try:
                # Offload blocking SQLite I/O onto a background thread pool.
                await asyncio.to_thread(self._persist_job_sync, job)
                self.logger.info(
                    "async_memory_job_completed",
                    task_id=job.task_id,
                    investor_id=job.investor_id,
                    category=job.category,
                )
            except Exception as exc:  # noqa: BLE001
                self.failed_count += 1
                self.logger.error(
                    "async_memory_job_failed",
                    task_id=job.task_id,
                    error=str(exc),
                )
            finally:
                self._queue.task_done()

    async def flush(self, timeout_seconds: float = 5.0) -> None:
        """Wait for all queued background memory jobs to finish (used in shutdown/tests)."""
        if self._queue is not None:
            await asyncio.wait_for(self._queue.join(), timeout=timeout_seconds)

    async def shutdown(self) -> None:
        """Drain pending writes and cancel the background worker cleanly."""
        await self.flush()
        if self._worker_task is not None and not self._worker_task.done():
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        self._worker_task = None
        self._queue = None


class AsyncMemoryBackgroundPlugin(BasePlugin):
    """ADK plugin triggering non-blocking session consolidation after each agent run."""

    def __init__(
        self,
        consolidator: AsyncMemoryConsolidator | None = None,
        *,
        name: str = "async_memory_consolidation_plugin",
    ) -> None:
        super().__init__(name=name)
        self.consolidator = consolidator or get_async_memory_consolidator()
        self.logger = get_logger("geo_equity_advisor.async_memory_plugin")

    async def after_run_callback(
        self,
        *,
        invocation_context: InvocationContext,
    ) -> None:
        """Schedule background Memory Bank + Vector Store sync after turn completion."""
        session = getattr(invocation_context, "session", None)
        memory_service = getattr(invocation_context, "memory_service", None)
        if session is None:
            return

        # 1. Non-blocking ADK MemoryService / Vertex AI Memory Bank consolidation.
        if memory_service is not None and hasattr(memory_service, "add_session_to_memory"):
            async def _sync_adk_memory() -> None:
                try:
                    await memory_service.add_session_to_memory(session)
                except Exception as exc:  # noqa: BLE001
                    self.logger.warning(
                        "adk_memory_bank_async_sync_skipped",
                        error=str(exc),
                    )

            asyncio.create_task(_sync_adk_memory(), name="adk-memory-bank-sync")

        # 2. Extract synthesized recommendation state into persistent vector memory.
        state: dict[str, Any] = getattr(session, "state", {}) or {}
        recommendation = state.get("timing_recommendation")
        if recommendation:
            investor_id = getattr(session, "user_id", "default_demo_investor")
            summary_str = str(recommendation)[:900]
            self.consolidator.enqueue_memory_write(
                investor_id=investor_id,
                category="EQUITY_DECISION",
                content=f"Session synthesis snapshot: {summary_str}",
            )


_DEFAULT_CONSOLIDATOR: AsyncMemoryConsolidator | None = None


def get_async_memory_consolidator() -> AsyncMemoryConsolidator:
    """Return the shared AsyncMemoryConsolidator singleton."""
    global _DEFAULT_CONSOLIDATOR
    if _DEFAULT_CONSOLIDATOR is None:
        _DEFAULT_CONSOLIDATOR = AsyncMemoryConsolidator()
    return _DEFAULT_CONSOLIDATOR
