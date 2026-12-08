"""Context bloat management via ADK EventsCompactionConfig, ContextCacheConfig, and sliding windows.

Combines three complementary mechanisms:
1. ADK `EventsCompactionConfig`: Automatically summarizes older conversation turns on
   an invocation interval while keeping `overlap_size` recent turns verbatim.
2. ADK `ContextCacheConfig`: Enables Gemini/Vertex AI prompt caching for static
   constitutions and tool schemas across multi-turn sessions.
3. `SlidingWindowCompactionManager`: Token-budget sliding-window compactor usable in
   deterministic tests or custom orchestrators to bound prompt growth.
"""

from __future__ import annotations

from dataclasses import dataclass

from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps.app import EventsCompactionConfig

from geo_equity_advisor.config.settings import AppSettings
from geo_equity_advisor.observability.logging_config import get_logger


def build_events_compaction_config(settings: AppSettings) -> EventsCompactionConfig:
    """Create the ADK EventsCompactionConfig attached to the root App."""
    return EventsCompactionConfig(
        compaction_interval=settings.compaction_interval,
        overlap_size=settings.compaction_overlap_size,
    )


def build_context_cache_config(settings: AppSettings) -> ContextCacheConfig:
    """Create the ADK ContextCacheConfig for Gemini/Vertex AI prompt caching."""
    return ContextCacheConfig(
        min_tokens=settings.context_cache_min_tokens,
        ttl_seconds=settings.context_cache_ttl_seconds,
    )


@dataclass(frozen=True)
class CompactedHistory:
    """Result of applying token-bounded sliding-window compaction to messages."""

    compacted_messages: list[dict[str, str]]
    summary_text: str | None
    original_message_count: int
    retained_message_count: int
    compacted_message_count: int
    estimated_tokens_before: int
    estimated_tokens_after: int


class SlidingWindowCompactionManager:
    """Deterministic token-aware sliding-window + summarization compactor."""

    def __init__(
        self,
        *,
        max_token_budget: int = 4000,
        recent_turn_window: int = 4,
    ) -> None:
        self.max_token_budget = max_token_budget
        self.recent_turn_window = max(2, recent_turn_window)
        self.logger = get_logger("geo_equity_advisor.compaction")

    @staticmethod
    def estimate_tokens(messages: list[dict[str, str]]) -> int:
        """Estimate token count (~4 characters per token heuristic)."""
        total_chars = sum(
            len(msg.get("role", "")) + len(msg.get("content", "")) for msg in messages
        )
        return max(1, total_chars // 4) if messages else 0

    def compact(self, messages: list[dict[str, str]]) -> CompactedHistory:
        """Summarize older turns when history exceeds the token budget or window."""
        tokens_before = self.estimate_tokens(messages)
        if (
            len(messages) <= self.recent_turn_window
            and tokens_before <= self.max_token_budget
        ):
            return CompactedHistory(
                compacted_messages=list(messages),
                summary_text=None,
                original_message_count=len(messages),
                retained_message_count=len(messages),
                compacted_message_count=0,
                estimated_tokens_before=tokens_before,
                estimated_tokens_after=tokens_before,
            )

        cutoff = max(1, len(messages) - self.recent_turn_window)
        older_messages = messages[:cutoff]
        recent_messages = messages[cutoff:]

        # Build concise rolling summary preserving tickers, countries, and decisions.
        bullet_lines: list[str] = []
        for idx, msg in enumerate(older_messages, start=1):
            role = msg.get("role", "unknown").upper()
            snippet = " ".join(msg.get("content", "").split())
            if len(snippet) > 160:
                snippet = snippet[:157] + "..."
            bullet_lines.append(f"- Turn {idx} ({role}): {snippet}")

        summary_text = (
            "[COMPACTED CONVERSATION SUMMARY]\n"
            + "\n".join(bullet_lines)
        )
        compacted_messages: list[dict[str, str]] = [
            {"role": "system", "content": summary_text},
            *recent_messages,
        ]
        tokens_after = self.estimate_tokens(compacted_messages)

        self.logger.info(
            "history_compacted",
            original_messages=len(messages),
            compacted_messages=len(older_messages),
            retained_messages=len(recent_messages),
            tokens_before=tokens_before,
            tokens_after=tokens_after,
        )
        return CompactedHistory(
            compacted_messages=compacted_messages,
            summary_text=summary_text,
            original_message_count=len(messages),
            retained_message_count=len(recent_messages),
            compacted_message_count=len(older_messages),
            estimated_tokens_before=tokens_before,
            estimated_tokens_after=tokens_after,
        )
