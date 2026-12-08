"""Unit tests for Category 1: Tool & Interface Design (docstrings, naming, schemas, guided errors)."""

from __future__ import annotations

import inspect

from geo_equity_advisor.schemas.models import (
    CompanyProfileOutput,
    CountrySociopoliticalOutput,
    HistoricalTechnicalsOutput,
    TimingSignalOutput,
    ToolRecoveryError,
    export_all_tool_json_schemas,
)
from geo_equity_advisor.tools.company_tools import (
    fetch_company_profile_and_domicile,
    list_supported_synthetic_equities,
)
from geo_equity_advisor.tools.geopolitical_tools import (
    fetch_country_political_and_social_context,
)
from geo_equity_advisor.tools.historical_tools import (
    fetch_historical_equity_ohlcv_and_technicals,
)
from geo_equity_advisor.tools.memory_tools import (
    retrieve_investor_risk_profile_from_memory,
    save_investor_preference_async,
)
from geo_equity_advisor.tools.signal_tools import calculate_buy_sell_timing_signal
from geo_equity_advisor.tools.trade_execution_tools import (
    stage_equity_trade_order_with_confirmation,
)


def test_all_tools_have_comprehensive_docstrings_and_descriptive_names() -> None:
    """Verify every tool uses explicit descriptive naming and documents args/returns."""
    tools = [
        list_supported_synthetic_equities,
        fetch_company_profile_and_domicile,
        fetch_historical_equity_ohlcv_and_technicals,
        fetch_country_political_and_social_context,
        calculate_buy_sell_timing_signal,
        retrieve_investor_risk_profile_from_memory,
        save_investor_preference_async,
        stage_equity_trade_order_with_confirmation,
    ]
    for fn in tools:
        doc = inspect.getdoc(fn) or ""
        assert len(doc) >= 120, f"Tool '{fn.__name__}' docstring is too short."
        assert "Returns:" in doc, f"Tool '{fn.__name__}' docstring must document Returns."
        assert "_" in fn.__name__, f"Tool '{fn.__name__}' should be descriptive snake_case."


def test_explicit_json_schemas_exported_for_all_models() -> None:
    """Ensure Pydantic v2 JSON schemas are strictly defined and exportable."""
    schemas = export_all_tool_json_schemas()
    expected = {
        "CompanyProfileInput",
        "CompanyProfileOutput",
        "HistoricalPriceInput",
        "HistoricalTechnicalsOutput",
        "CountrySociopoliticalInput",
        "CountrySociopoliticalOutput",
        "TimingSignalInput",
        "TimingSignalOutput",
        "TradeOrderInput",
        "TradeOrderOutput",
        "EquityTimingRecommendation",
        "ToolRecoveryError",
    }
    assert expected.issubset(set(schemas.keys()))
    for name in expected:
        assert schemas[name].get("additionalProperties") is False


def test_bullish_historical_plus_stable_norway_yields_buy_or_strong_buy() -> None:
    """NRDX (Norway): bullish technicals + low sovereign risk -> STRONG_BUY / BUY."""
    profile = CompanyProfileOutput.model_validate(fetch_company_profile_and_domicile("NRDX"))
    assert profile.country_code == "NO"

    hist = HistoricalTechnicalsOutput.model_validate(
        fetch_historical_equity_ohlcv_and_technicals("NRDX", lookback_days=60)
    )
    assert hist.trend_regime == "BULLISH"
    assert hist.technical_score > 0.3

    geo = CountrySociopoliticalOutput.model_validate(
        fetch_country_political_and_social_context(profile.country_code, profile.sector)
    )
    assert geo.sovereign_risk_tier == "LOW"
    assert geo.sociopolitical_score > 0.4

    signal = TimingSignalOutput.model_validate(
        calculate_buy_sell_timing_signal(
            ticker="NRDX",
            technical_score=hist.technical_score,
            sociopolitical_score=geo.sociopolitical_score,
            sovereign_risk_tier=geo.sovereign_risk_tier,
            rsi_14=hist.rsi_14,
            election_within_180_days=geo.election_within_180_days,
        )
    )
    assert signal.action in {"STRONG_BUY", "BUY"}
    assert signal.geopolitical_veto_applied is False


def test_geopolitical_veto_overrides_bullish_technicals_in_critical_country() -> None:
    """SOLX (Mexico): bullish chart contradicted by CRITICAL political/social turmoil -> vetoed."""
    profile = CompanyProfileOutput.model_validate(fetch_company_profile_and_domicile("SOLX"))
    hist = HistoricalTechnicalsOutput.model_validate(
        fetch_historical_equity_ohlcv_and_technicals("SOLX", lookback_days=60)
    )
    geo = CountrySociopoliticalOutput.model_validate(
        fetch_country_political_and_social_context(profile.country_code, profile.sector)
    )
    assert hist.technical_score > 0.25
    assert geo.sovereign_risk_tier == "CRITICAL"
    assert geo.sociopolitical_score < -0.5

    signal = TimingSignalOutput.model_validate(
        calculate_buy_sell_timing_signal(
            ticker="SOLX",
            technical_score=hist.technical_score,
            sociopolitical_score=geo.sociopolitical_score,
            sovereign_risk_tier=geo.sovereign_risk_tier,
            rsi_14=hist.rsi_14,
            election_within_180_days=geo.election_within_180_days,
        )
    )
    assert signal.action not in {"BUY", "STRONG_BUY"}
    assert signal.geopolitical_veto_applied is True
    assert signal.signal_conflict_detected is True


def test_bearish_technicals_plus_elevated_brazil_risk_yields_sell() -> None:
    """BRVX (Brazil): bearish chart + elevated fiscal/labor headwinds -> SELL / STRONG_SELL."""
    profile = CompanyProfileOutput.model_validate(fetch_company_profile_and_domicile("BRVX"))
    hist = HistoricalTechnicalsOutput.model_validate(
        fetch_historical_equity_ohlcv_and_technicals("BRVX", lookback_days=60)
    )
    geo = CountrySociopoliticalOutput.model_validate(
        fetch_country_political_and_social_context(profile.country_code, profile.sector)
    )
    signal = TimingSignalOutput.model_validate(
        calculate_buy_sell_timing_signal(
            ticker="BRVX",
            technical_score=hist.technical_score,
            sociopolitical_score=geo.sociopolitical_score,
            sovereign_risk_tier=geo.sovereign_risk_tier,
            rsi_14=hist.rsi_14,
            election_within_180_days=geo.election_within_180_days,
        )
    )
    assert signal.action in {"SELL", "STRONG_SELL"}


def test_guided_error_handling_never_crashes_and_instructs_llm_recovery() -> None:
    """Invalid ticker, lookback range, and country codes return ToolRecoveryError payloads."""
    unknown_ticker = ToolRecoveryError.model_validate(
        fetch_company_profile_and_domicile("ZZZZ")
    )
    assert unknown_ticker.error_code == "TICKER_NOT_FOUND"
    assert "list_supported_synthetic_equities" in unknown_ticker.recovery_instructions
    assert "NRDX" in unknown_ticker.valid_options

    bad_lookback = ToolRecoveryError.model_validate(
        fetch_historical_equity_ohlcv_and_technicals("NRDX", lookback_days=500)
    )
    assert bad_lookback.error_code == "INVALID_HISTORICAL_QUERY_PARAMS"
    assert "14 and 90" in bad_lookback.recovery_instructions

    bad_country = ToolRecoveryError.model_validate(
        fetch_country_political_and_social_context("XX", "Energy")
    )
    assert bad_country.error_code == "COUNTRY_NOT_IN_CATALOG"
    assert "MX" in bad_country.valid_options
