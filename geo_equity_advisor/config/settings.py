"""Centralized runtime settings loaded strictly from environment and Secret Manager."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from geo_equity_advisor.config.secrets import SecretManagerClient


@dataclass(frozen=True)
class AppSettings:
    """Immutable runtime settings for the Geo-Equity Advisor ADK application."""

    app_name: str = "geo_equity_advisor"
    environment: str = "development"
    google_cloud_project: str = ""
    google_cloud_location: str = "us-central1"
    use_vertex_ai: bool = False
    use_secret_manager: bool = False

    # Strategic model tiers (Flash for fast tasks, Pro for complex synthesis/planning)
    fast_model: str = "gemini-2.5-flash"
    reasoning_model: str = "gemini-2.5-pro"

    # Persistent session & memory stores
    session_db_url: str = "sqlite+aiosqlite:///./data/geo_equity_sessions.db"
    vector_memory_db_path: str = "./data/geo_equity_vector_memory.db"
    vertex_agent_engine_id: str = ""
    vertex_search_datastore_id: str = ""

    # History compaction & context caching
    compaction_interval: int = 4
    compaction_overlap_size: int = 1
    compaction_token_threshold: int = 12000
    context_cache_min_tokens: int = 2048
    context_cache_ttl_seconds: int = 1800

    # Guardrails & Human-in-the-Loop controls
    max_single_order_notional_usd: float = 25000.0
    model_armor_template_id: str = ""
    enable_cloud_dlp: bool = False

    # Observability & distributed tracing
    log_level: str = "INFO"
    otel_service_name: str = "geo-equity-advisor-agent"
    otel_exporter: str = "console"  # "cloud_trace" | "otlp" | "console" | "none"
    otel_otlp_endpoint: str = ""

    # Secret references (never hardcoded!)
    gemini_api_key_secret_name: str = "geo-equity-gemini-api-key"
    session_db_url_secret_name: str = "geo-equity-session-db-url"
    resolved_api_key_present: bool = field(default=False, repr=False)


def load_settings(secret_client: SecretManagerClient | None = None) -> AppSettings:
    """Load application settings from environment variables and Secret Manager."""
    client = secret_client or SecretManagerClient()
    use_sm = os.getenv("USE_SECRET_MANAGER", "false").lower() == "true"

    # Resolve runtime credentials via Secret Manager when enabled (zero hardcoded keys).
    resolved_api_key = client.get_secret(
        os.getenv("GEMINI_API_KEY_SECRET_NAME", "geo-equity-gemini-api-key"),
        env_var="GOOGLE_API_KEY",
        required=False,
    )
    if resolved_api_key and not os.getenv("GOOGLE_API_KEY"):
        os.environ["GOOGLE_API_KEY"] = resolved_api_key

    resolved_db_url = (
        client.get_secret(
            os.getenv("SESSION_DB_URL_SECRET_NAME", "geo-equity-session-db-url"),
            env_var="SESSION_DB_URL",
            required=False,
            default="sqlite+aiosqlite:///./data/geo_equity_sessions.db",
        )
        or "sqlite+aiosqlite:///./data/geo_equity_sessions.db"
    )

    return AppSettings(
        app_name=os.getenv("APP_NAME", "geo_equity_advisor"),
        environment=os.getenv("ENVIRONMENT", "development"),
        google_cloud_project=os.getenv("GOOGLE_CLOUD_PROJECT", ""),
        google_cloud_location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
        use_vertex_ai=os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() == "true",
        use_secret_manager=use_sm,
        fast_model=os.getenv("FAST_MODEL_NAME", "gemini-2.5-flash"),
        reasoning_model=os.getenv("REASONING_MODEL_NAME", "gemini-2.5-pro"),
        session_db_url=resolved_db_url,
        vector_memory_db_path=os.getenv(
            "VECTOR_MEMORY_DB_PATH", "./data/geo_equity_vector_memory.db"
        ),
        vertex_agent_engine_id=os.getenv("VERTEX_AGENT_ENGINE_ID", ""),
        vertex_search_datastore_id=os.getenv("VERTEX_SEARCH_DATASTORE_ID", ""),
        compaction_interval=int(os.getenv("COMPACTION_INTERVAL", "4")),
        compaction_overlap_size=int(os.getenv("COMPACTION_OVERLAP_SIZE", "1")),
        compaction_token_threshold=int(os.getenv("COMPACTION_TOKEN_THRESHOLD", "12000")),
        context_cache_min_tokens=int(os.getenv("CONTEXT_CACHE_MIN_TOKENS", "2048")),
        context_cache_ttl_seconds=int(os.getenv("CONTEXT_CACHE_TTL_SECONDS", "1800")),
        max_single_order_notional_usd=float(
            os.getenv("MAX_SINGLE_ORDER_NOTIONAL_USD", "25000.0")
        ),
        model_armor_template_id=os.getenv("MODEL_ARMOR_TEMPLATE_ID", ""),
        enable_cloud_dlp=os.getenv("ENABLE_CLOUD_DLP", "false").lower() == "true",
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        otel_service_name=os.getenv("OTEL_SERVICE_NAME", "geo-equity-advisor-agent"),
        otel_exporter=os.getenv("OTEL_EXPORTER", "console"),
        otel_otlp_endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", ""),
        resolved_api_key_present=bool(resolved_api_key),
    )
