"""Persistent Session State & Semantic Vector Memory Store.

Provides durable persistence across restarts and multi-turn conversations:
1. ADK Session Service Factory (`create_adk_session_service`):
   - Connects to a persistent relational database via `DatabaseSessionService`
     (SQLite locally via `sqlite+aiosqlite:///...`, Cloud SQL PostgreSQL in GCP).
2. ADK Long-Term Memory Service Factory (`create_adk_memory_service`):
   - Uses Google Cloud `VertexAiMemoryBankService` when `VERTEX_AGENT_ENGINE_ID`
     and `GOOGLE_CLOUD_PROJECT` are configured; falls back cleanly for local dev.
3. Persistent SQLite Vector Store (`PersistentVectorMemoryStore`):
   - Stores PII-scrubbed investor risk profiles, watchlists, and equity timing
     analyses with normalized vector embeddings for cosine-similarity retrieval,
     plus optional Vertex AI Search datastore hook (`VERTEX_SEARCH_DATASTORE_ID`).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from google.adk.memory import BaseMemoryService, InMemoryMemoryService
from google.adk.sessions import BaseSessionService, DatabaseSessionService

from geo_equity_advisor.config.settings import AppSettings
from geo_equity_advisor.observability.logging_config import get_logger
from geo_equity_advisor.observability.pii_redactor import PIIRedactor, get_pii_redactor
from geo_equity_advisor.observability.tracing import get_tracer

_VECTOR_DIMS = 64
_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def compute_deterministic_embedding(text: str, dims: int = _VECTOR_DIMS) -> list[float]:
    """Compute a deterministic L2-normalized semantic feature vector.

    Uses hashed unigram + bigram projections so local vector retrieval works
    offline in CI/CD without requiring external embedding API keys.
    """
    vec = [0.0] * dims
    tokens = _TOKEN_RE.findall(text.lower())
    if not tokens:
        return vec

    features = list(tokens) + [
        f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)
    ]
    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "big") % dims
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[bucket] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [round(v / norm, 6) for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two equal-length normalized vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True))


@dataclass(frozen=True)
class MemoryRecord:
    """Persistent semantic memory entry stored in SQLite vector store."""

    memory_id: str
    investor_id: str
    category: str
    ticker: str | None
    content: str
    created_at_utc: str
    similarity_score: float = 1.0


class PersistentVectorMemoryStore:
    """Durable SQLite-backed vector memory store with PII scrubbing on write."""

    def __init__(
        self,
        db_path: str = "./data/geo_equity_vector_memory.db",
        *,
        redactor: PIIRedactor | None = None,
        vertex_search_datastore_id: str | None = None,
    ) -> None:
        self.db_path = db_path
        self.redactor = redactor or get_pii_redactor()
        self.vertex_search_datastore_id = (
            vertex_search_datastore_id
            or os.getenv("VERTEX_SEARCH_DATASTORE_ID", "").strip()
        )
        self.logger = get_logger("geo_equity_advisor.vector_store")
        self.tracer = get_tracer("geo_equity_advisor.vector_store")
        self._initialize_schema()

    def _connect(self) -> sqlite3.Connection:
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS investor_profiles (
                    investor_id TEXT PRIMARY KEY,
                    risk_tolerance TEXT NOT NULL DEFAULT 'MODERATE',
                    preferred_horizon TEXT NOT NULL DEFAULT '6-18 months',
                    max_single_order_usd REAL NOT NULL DEFAULT 25000.0,
                    updated_at_utc TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS semantic_memories (
                    memory_id TEXT PRIMARY KEY,
                    investor_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    ticker TEXT,
                    content TEXT NOT NULL,
                    embedding_json TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_semantic_memories_investor
                ON semantic_memories (investor_id, created_at_utc DESC)
                """
            )
            conn.commit()

    def upsert_investor_profile(
        self,
        investor_id: str,
        *,
        risk_tolerance: str = "MODERATE",
        preferred_horizon: str = "6-18 months",
        max_single_order_usd: float = 25000.0,
    ) -> dict[str, Any]:
        """Persist or update structured investor risk parameters."""
        safe_investor = self.redactor.redact_text(investor_id).redacted_text
        now_utc = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO investor_profiles (
                    investor_id, risk_tolerance, preferred_horizon,
                    max_single_order_usd, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(investor_id) DO UPDATE SET
                    risk_tolerance = excluded.risk_tolerance,
                    preferred_horizon = excluded.preferred_horizon,
                    max_single_order_usd = excluded.max_single_order_usd,
                    updated_at_utc = excluded.updated_at_utc
                """,
                (
                    safe_investor,
                    risk_tolerance.upper(),
                    preferred_horizon,
                    float(max_single_order_usd),
                    now_utc,
                ),
            )
            conn.commit()
        return {
            "investor_id": safe_investor,
            "risk_tolerance": risk_tolerance.upper(),
            "preferred_horizon": preferred_horizon,
            "max_single_order_usd": float(max_single_order_usd),
        }

    def get_investor_profile(self, investor_id: str) -> dict[str, Any]:
        """Retrieve persistent investor profile or seed sensible educational defaults."""
        safe_investor = self.redactor.redact_text(investor_id).redacted_text
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM investor_profiles WHERE investor_id = ?",
                (safe_investor,),
            ).fetchone()
        if row is None:
            return self.upsert_investor_profile(safe_investor)
        return dict(row)

    def add_memory(
        self,
        *,
        investor_id: str,
        category: str,
        content: str,
        ticker: str | None = None,
    ) -> MemoryRecord:
        """Scrub PII, embed text, and persist a semantic memory entry."""
        with self.tracer.start_as_current_span("equity_advisor.vector_store.add_memory"):
            safe_investor = self.redactor.redact_text(investor_id).redacted_text
            redaction = self.redactor.redact_text(content)
            clean_content = redaction.redacted_text
            embedding = compute_deterministic_embedding(
                f"{category} {ticker or ''} {clean_content}"
            )
            memory_id = f"mem-{uuid.uuid4().hex[:12]}"
            now_utc = datetime.now(timezone.utc).isoformat()

            # Auto-detect explicit risk tolerance preference updates.
            lowered = clean_content.lower()
            if category == "RISK_PREFERENCE":
                if "conservative" in lowered:
                    self.upsert_investor_profile(safe_investor, risk_tolerance="CONSERVATIVE")
                elif "aggressive" in lowered:
                    self.upsert_investor_profile(safe_investor, risk_tolerance="AGGRESSIVE")
                elif "moderate" in lowered:
                    self.upsert_investor_profile(safe_investor, risk_tolerance="MODERATE")

            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO semantic_memories (
                        memory_id, investor_id, category, ticker,
                        content, embedding_json, created_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        memory_id,
                        safe_investor,
                        category,
                        ticker.upper() if ticker else None,
                        clean_content,
                        json.dumps(embedding),
                        now_utc,
                    ),
                )
                conn.commit()

            self.logger.info(
                "vector_memory_persisted",
                memory_id=memory_id,
                investor_id=safe_investor,
                category=category,
                ticker=ticker,
                pii_scrubbed=redaction.had_pii,
            )
            return MemoryRecord(
                memory_id=memory_id,
                investor_id=safe_investor,
                category=category,
                ticker=ticker.upper() if ticker else None,
                content=clean_content,
                created_at_utc=now_utc,
                similarity_score=1.0,
            )

    def search_memories(
        self,
        *,
        investor_id: str,
        query: str,
        top_k: int = 5,
    ) -> list[MemoryRecord]:
        """Retrieve top-k semantically relevant memories via cosine similarity."""
        with self.tracer.start_as_current_span("equity_advisor.vector_store.search"):
            safe_investor = self.redactor.redact_text(investor_id).redacted_text
            query_vec = compute_deterministic_embedding(query)

            with self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT memory_id, investor_id, category, ticker, content,
                           embedding_json, created_at_utc
                    FROM semantic_memories
                    WHERE investor_id = ?
                    ORDER BY created_at_utc DESC
                    LIMIT 200
                    """,
                    (safe_investor,),
                ).fetchall()

            scored: list[MemoryRecord] = []
            for row in rows:
                stored_vec = json.loads(row["embedding_json"])
                sim = round(cosine_similarity(query_vec, stored_vec), 4)
                scored.append(
                    MemoryRecord(
                        memory_id=row["memory_id"],
                        investor_id=row["investor_id"],
                        category=row["category"],
                        ticker=row["ticker"],
                        content=row["content"],
                        created_at_utc=row["created_at_utc"],
                        similarity_score=sim,
                    )
                )

            scored.sort(key=lambda item: (item.similarity_score, item.created_at_utc), reverse=True)
            return scored[:top_k]


def create_adk_session_service(settings: AppSettings) -> BaseSessionService:
    """Create a persistent ADK DatabaseSessionService (SQLite locally, Cloud SQL in GCP)."""
    db_url = settings.session_db_url
    if db_url.startswith("sqlite"):
        # Ensure parent directory exists for SQLite file paths.
        path_part = db_url.split("///", maxsplit=1)[-1]
        if path_part and path_part != ":memory:":
            Path(path_part).parent.mkdir(parents=True, exist_ok=True)
    return DatabaseSessionService(db_url=db_url)


def create_adk_memory_service(settings: AppSettings) -> BaseMemoryService:
    """Create VertexAiMemoryBankService in GCP or InMemoryMemoryService locally."""
    if settings.vertex_agent_engine_id and settings.google_cloud_project:
        from google.adk.memory import VertexAiMemoryBankService

        return VertexAiMemoryBankService(
            project=settings.google_cloud_project,
            location=settings.google_cloud_location,
            agent_engine_id=settings.vertex_agent_engine_id,
        )
    return InMemoryMemoryService()


_DEFAULT_VECTOR_STORE: PersistentVectorMemoryStore | None = None


def get_vector_memory_store(
    db_path: str | None = None,
) -> PersistentVectorMemoryStore:
    """Return the shared PersistentVectorMemoryStore instance."""
    global _DEFAULT_VECTOR_STORE
    target_path = db_path or os.getenv(
        "VECTOR_MEMORY_DB_PATH", "./data/geo_equity_vector_memory.db"
    )
    if _DEFAULT_VECTOR_STORE is None or _DEFAULT_VECTOR_STORE.db_path != target_path:
        _DEFAULT_VECTOR_STORE = PersistentVectorMemoryStore(db_path=target_path)
    return _DEFAULT_VECTOR_STORE
