"""Strict Pydantic v2 input and output JSON schemas for Geo-Equity Advisor.

All tools validate LLM-supplied arguments against explicit input schemas and
serialize deterministic output schemas (or structured `ToolRecoveryError`
payloads) so the model receives strictly typed data and actionable recovery
guidance instead of raw exceptions.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictBaseModel(BaseModel):
    """Base model forbidding unexpected fields to constrain LLM tool calls."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ToolRecoveryError(StrictBaseModel):
    """Structured guided error payload returned to the LLM for self-recovery."""

    status: Literal["error"] = "error"
    error_code: str = Field(
        ...,
        description="Machine-readable error identifier (e.g., TICKER_NOT_FOUND).",
    )
    message: str = Field(
        ...,
        description="Human-readable explanation of why the tool invocation failed.",
    )
    recovery_instructions: str = Field(
        ...,
        description="Actionable next step the LLM should execute to recover gracefully.",
    )
    valid_options: list[str] = Field(
        default_factory=list,
        description="Valid enumerated values or tickers the LLM may retry with.",
    )
    retryable: bool = Field(
        default=True,
        description="Indicates whether retrying with corrected inputs can succeed.",
    )


class CompanySummaryItem(StrictBaseModel):
    """Concise catalog item for a synthetic equity."""

    ticker: str = Field(..., pattern=r"^[A-Z]{2,6}$")
    company_name: str
    sector: str
    country_code: str = Field(..., pattern=r"^[A-Z]{2}$")
    country_name: str
    exchange: str


class SupportedEquitiesOutput(StrictBaseModel):
    """Output schema listing all available synthetic companies in the demo catalog."""

    status: Literal["success"] = "success"
    disclaimer: str = Field(
        default=(
            "SYNTHETIC EDUCATIONAL DATA ONLY: All tickers, prices, and geopolitical "
            "events are synthetic toy examples for AgentOps evaluation, not real "
            "investment advice."
        )
    )
    equities: list[CompanySummaryItem]


class CompanyProfileInput(StrictBaseModel):
    """Strict input schema for looking up a company's profile and domicile."""

    ticker: str = Field(
        ...,
        min_length=2,
        max_length=6,
        description="Uppercase equity ticker symbol (e.g., 'SOLX', 'BRVX', 'NRDX').",
    )

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        cleaned = value.strip().upper().lstrip("$")
        if not cleaned.isalpha():
            raise ValueError("Ticker must contain only alphabetic characters.")
        return cleaned


class CompanyProfileOutput(StrictBaseModel):
    """Output schema for a company's headquarters domicile, sector, and exposure."""

    status: Literal["success"] = "success"
    ticker: str
    company_name: str
    sector: str
    country_code: str = Field(..., pattern=r"^[A-Z]{2}$")
    country_name: str
    exchange: str
    currency: str
    market_cap_usd_billions: float = Field(..., gt=0)
    domestic_revenue_share_pct: float = Field(..., ge=0.0, le=100.0)
    export_dependency_pct: float = Field(..., ge=0.0, le=100.0)
    regulatory_sensitivity: Literal["LOW", "MODERATE", "HIGH"]
    business_summary: str


class HistoricalPriceInput(StrictBaseModel):
    """Strict input schema for fetching historical OHLCV and technical indicators."""

    ticker: str = Field(
        ...,
        min_length=2,
        max_length=6,
        description="Uppercase equity ticker symbol (e.g., 'SOLX', 'NRDX').",
    )
    lookback_days: int = Field(
        default=60,
        ge=14,
        le=90,
        description="Number of trailing synthetic trading sessions to analyze (14-90).",
    )

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        return value.strip().upper().lstrip("$")


class HistoricalTechnicalsOutput(StrictBaseModel):
    """Output schema containing computed technical indicators and quantitative score."""

    status: Literal["success"] = "success"
    ticker: str
    lookback_days: int
    latest_close_usd: float = Field(..., gt=0)
    period_high_usd: float = Field(..., gt=0)
    period_low_usd: float = Field(..., gt=0)
    period_return_pct: float
    sma_20_usd: float = Field(..., gt=0)
    sma_50_usd: float = Field(..., gt=0)
    rsi_14: float = Field(..., ge=0.0, le=100.0)
    macd_line: float
    macd_signal: float
    macd_histogram: float
    annualized_volatility_pct: float = Field(..., ge=0.0)
    max_drawdown_pct: float = Field(..., le=0.0)
    volume_ratio_vs_20d_avg: float = Field(..., gt=0)
    trend_regime: Literal["BULLISH", "NEUTRAL", "BEARISH"]
    technical_score: float = Field(
        ...,
        ge=-1.0,
        le=1.0,
        description="Normalized technical momentum score from -1.0 (bearish) to +1.0 (bullish).",
    )
    key_technical_observations: list[str]


class CountrySociopoliticalInput(StrictBaseModel):
    """Strict input schema for retrieving country-level political and social context."""

    country_code: str = Field(
        ...,
        min_length=2,
        max_length=2,
        description="ISO 3166-1 alpha-2 country code (e.g., 'MX', 'BR', 'NO', 'JP', 'DE', 'US').",
    )
    sector: str = Field(
        default="General",
        min_length=2,
        max_length=80,
        description="Company industry sector to evaluate policy and social sensitivity.",
    )

    @field_validator("country_code")
    @classmethod
    def normalize_country_code(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if len(cleaned) != 2 or not cleaned.isalpha():
            raise ValueError("country_code must be a 2-letter ISO alpha-2 code.")
        return cleaned


class SociopoliticalEvent(StrictBaseModel):
    """Structured political, regulatory, or social event affecting equity timing."""

    date: str
    category: Literal[
        "ELECTION_CYCLE",
        "REGULATORY_POLICY",
        "MONETARY_FISCAL",
        "SOCIAL_UNREST",
        "TRADE_TARIFF",
        "LABOR_DEMOGRAPHICS",
    ]
    headline: str
    impact_direction: Literal["TAILWIND", "NEUTRAL", "HEADWIND"]
    severity_score: float = Field(..., ge=0.0, le=1.0)


class CountrySociopoliticalOutput(StrictBaseModel):
    """Output schema for country political stability and social climate indicators."""

    status: Literal["success"] = "success"
    country_code: str
    country_name: str
    evaluated_sector: str
    political_stability_index: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="0 (extreme instability) to 100 (highly stable governance).",
    )
    social_cohesion_index: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="0 (widespread unrest/strikes) to 100 (strong social consensus).",
    )
    policy_predictability_index: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="0 (abrupt rule changes) to 100 (predictable regulatory framework).",
    )
    inflation_yoy_pct: float
    central_bank_rate_pct: float
    sovereign_risk_tier: Literal["LOW", "MODERATE", "ELEVATED", "CRITICAL"]
    election_within_180_days: bool
    sector_policy_alignment: Literal["FAVORABLE", "NEUTRAL", "ADVERSE"]
    sociopolitical_score: float = Field(
        ...,
        ge=-1.0,
        le=1.0,
        description="Normalized macro-political score from -1.0 (severe risk) to +1.0 (strong tailwind).",
    )
    recent_events: list[SociopoliticalEvent]
    context_summary: str


class TimingSignalInput(StrictBaseModel):
    """Strict input schema for combining historical technicals and country context."""

    ticker: str = Field(..., min_length=2, max_length=6)
    technical_score: float = Field(..., ge=-1.0, le=1.0)
    sociopolitical_score: float = Field(..., ge=-1.0, le=1.0)
    sovereign_risk_tier: Literal["LOW", "MODERATE", "ELEVATED", "CRITICAL"]
    rsi_14: float = Field(..., ge=0.0, le=100.0)
    investor_risk_tolerance: Literal["CONSERVATIVE", "MODERATE", "AGGRESSIVE"] = (
        "MODERATE"
    )
    election_within_180_days: bool = False

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        return value.strip().upper().lstrip("$")


class TimingSignalOutput(StrictBaseModel):
    """Deterministic multi-factor buy/sell timing verdict."""

    status: Literal["success"] = "success"
    ticker: str
    action: Literal["STRONG_BUY", "BUY", "HOLD", "SELL", "STRONG_SELL"]
    composite_score: float = Field(..., ge=-1.0, le=1.0)
    confidence: float = Field(..., ge=0.0, le=1.0)
    technical_weight: float
    sociopolitical_weight: float
    geopolitical_veto_applied: bool
    signal_conflict_detected: bool
    suggested_time_horizon: str
    rationale_factors: list[str]
    risk_mitigations: list[str]


class TradeOrderInput(StrictBaseModel):
    """Strict input schema for staging a simulated equity order requiring HITL approval."""

    ticker: str = Field(..., min_length=2, max_length=6)
    side: Literal["BUY", "SELL"]
    quantity: int = Field(..., gt=0, le=10000)
    order_type: Literal["MARKET", "LIMIT"] = "LIMIT"
    limit_price_usd: float | None = Field(default=None, gt=0)
    rationale_summary: str = Field(..., min_length=10, max_length=500)

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        return value.strip().upper().lstrip("$")


class TradeOrderOutput(StrictBaseModel):
    """Output schema for a Human-in-the-Loop gated simulated trade order."""

    status: Literal[
        "awaiting_human_confirmation",
        "executed_simulated",
        "rejected_by_human",
        "blocked_by_policy",
    ]
    order_id: str
    ticker: str
    side: Literal["BUY", "SELL"]
    quantity: int
    estimated_price_usd: float
    estimated_notional_usd: float
    human_confirmed: bool
    confirmation_message: str
    disclaimer: str = (
        "SIMULATED PAPER TRADE ONLY: No real brokerage order has been transmitted."
    )


class InvestorProfileInput(StrictBaseModel):
    """Strict input schema for fetching long-term investor risk profile from memory."""

    investor_id: str = Field(
        default="default_demo_investor",
        min_length=3,
        max_length=64,
        description="Synthetic user identifier (never pass raw PII such as email/SSN).",
    )
    query: str = Field(
        default="risk tolerance preferred regions watched tickers",
        min_length=3,
        max_length=200,
        description="Semantic lookup query for persistent vector memory.",
    )


class InvestorProfileOutput(StrictBaseModel):
    """Output schema for persistent investor preferences retrieved from memory."""

    status: Literal["success"] = "success"
    investor_id: str
    risk_tolerance: Literal["CONSERVATIVE", "MODERATE", "AGGRESSIVE"]
    preferred_horizon: str
    max_single_order_usd: float
    recalled_memories: list[dict[str, Any]]


class SaveMemoryInput(StrictBaseModel):
    """Strict input schema for queuing an async memory write."""

    investor_id: str = Field(default="default_demo_investor", min_length=3, max_length=64)
    category: Literal["RISK_PREFERENCE", "WATCHLIST", "EQUITY_DECISION", "MACRO_NOTE"]
    content: str = Field(..., min_length=5, max_length=1000)
    ticker: str | None = Field(default=None, max_length=6)


class SaveMemoryOutput(StrictBaseModel):
    """Output schema confirming an async non-blocking memory task was queued."""

    status: Literal["queued_async"] = "queued_async"
    task_id: str
    investor_id: str
    category: str
    pii_scrubbed: bool
    message: str


class EquityTimingRecommendation(StrictBaseModel):
    """Final structured LLM output schema for TimingDecisionSynthesizerAgent."""

    ticker: str
    company_name: str
    country_name: str
    recommended_action: Literal["STRONG_BUY", "BUY", "HOLD", "SELL", "STRONG_SELL"]
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    composite_score: float = Field(..., ge=-1.0, le=1.0)
    geopolitical_veto_applied: bool
    historical_data_rationale: str = Field(
        ...,
        description="Evidence grounded strictly in computed OHLCV technical indicators.",
    )
    political_social_context_rationale: str = Field(
        ...,
        description="Evidence grounded strictly in country political/social indicators and events.",
    )
    entry_or_exit_timing_guidance: str = Field(
        ...,
        description="Concrete timing conditions (e.g., wait for post-election clarity or pullback).",
    )
    key_risks: list[str]
    educational_disclaimer: str = Field(
        default=(
            "Educational synthetic simulation only — not licensed financial or "
            "investment advice."
        )
    )


class CriticEvaluationOutput(StrictBaseModel):
    """Structured self-evaluation schema emitted by SelfEvaluationCriticAgent."""

    passed_quality_gate: bool
    historical_grounding_verified: bool
    sociopolitical_grounding_verified: bool
    disclaimer_verified: bool
    consistency_score: float = Field(..., ge=0.0, le=1.0)
    issues_found: list[str] = Field(default_factory=list)
    final_user_summary: str


def export_all_tool_json_schemas() -> dict[str, dict[str, Any]]:
    """Return explicit JSON Schema dictionaries for all tool inputs and outputs."""
    models = [
        CompanyProfileInput,
        CompanyProfileOutput,
        HistoricalPriceInput,
        HistoricalTechnicalsOutput,
        CountrySociopoliticalInput,
        CountrySociopoliticalOutput,
        TimingSignalInput,
        TimingSignalOutput,
        TradeOrderInput,
        TradeOrderOutput,
        InvestorProfileInput,
        InvestorProfileOutput,
        SaveMemoryInput,
        SaveMemoryOutput,
        EquityTimingRecommendation,
        CriticEvaluationOutput,
        ToolRecoveryError,
    ]
    return {model.__name__: model.model_json_schema() for model in models}
