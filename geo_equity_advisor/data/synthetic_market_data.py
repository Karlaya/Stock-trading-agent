"""Strictly synthetic educational market & sociopolitical datasets.

SECURITY & COMPLIANCE NOTICE:
All companies, tickers, historical price series, and country sociopolitical
scenarios in this module are 100% synthetic/toy examples created solely for
demonstrating AgentOps best practices. They contain NO real customer data,
NO proprietary feeds, and NO financial advice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any


@dataclass(frozen=True)
class SyntheticBar:
    """Single synthetic daily OHLCV market bar."""

    session_date: str
    open_usd: float
    high_usd: float
    low_usd: float
    close_usd: float
    volume: int


SYNTHETIC_COMPANIES: dict[str, dict[str, Any]] = {
    "NRDX": {
        "ticker": "NRDX",
        "company_name": "NordVind Offshore Energy ASA (Synthetic)",
        "sector": "Renewable Energy",
        "country_code": "NO",
        "country_name": "Norway",
        "exchange": "OSLO-SYN",
        "currency": "USD",
        "market_cap_usd_billions": 18.4,
        "domestic_revenue_share_pct": 62.0,
        "export_dependency_pct": 38.0,
        "regulatory_sensitivity": "MODERATE",
        "business_summary": (
            "Synthetic offshore wind and grid-storage operator headquartered in Oslo "
            "with long-term Nordic sovereign clean-energy concessions."
        ),
        "price_seed": {
            "start_price": 74.0,
            "daily_drift": 0.0028,
            "wave_amp": 4.2,
            "wave_period": 14.0,
            "base_volume": 1_850_000,
            "volume_surge_last_5d": 1.28,
        },
    },
    "SOLX": {
        "ticker": "SOLX",
        "company_name": "Solaris Grid & Manufacturing S.A. (Synthetic)",
        "sector": "Industrial Manufacturing",
        "country_code": "MX",
        "country_name": "Mexico",
        "exchange": "BMV-SYN",
        "currency": "USD",
        "market_cap_usd_billions": 11.2,
        "domestic_revenue_share_pct": 48.0,
        "export_dependency_pct": 52.0,
        "regulatory_sensitivity": "HIGH",
        "business_summary": (
            "Synthetic nearshoring electrical equipment manufacturer based in Monterrey "
            "exposed to cross-border trade rules, energy permitting, and labor policy."
        ),
        "price_seed": {
            "start_price": 46.0,
            "daily_drift": 0.0032,
            "wave_amp": 3.4,
            "wave_period": 11.0,
            "base_volume": 2_400_000,
            "volume_surge_last_5d": 1.35,
        },
    },
    "BRVX": {
        "ticker": "BRVX",
        "company_name": "Brasilia Verde Minerals S.A. (Synthetic)",
        "sector": "Materials & Mining",
        "country_code": "BR",
        "country_name": "Brazil",
        "exchange": "B3-SYN",
        "currency": "USD",
        "market_cap_usd_billions": 24.9,
        "domestic_revenue_share_pct": 35.0,
        "export_dependency_pct": 65.0,
        "regulatory_sensitivity": "HIGH",
        "business_summary": (
            "Synthetic critical-minerals producer operating across Minas Gerais with high "
            "exposure to environmental licensing, fiscal reform, and logistics strikes."
        ),
        "price_seed": {
            "start_price": 62.0,
            "daily_drift": -0.0032,
            "wave_amp": 2.8,
            "wave_period": 10.0,
            "base_volume": 3_100_000,
            "volume_surge_last_5d": 1.42,
        },
    },
    "JPQX": {
        "ticker": "JPQX",
        "company_name": "Kyoto Quantum Precision K.K. (Synthetic)",
        "sector": "Semiconductors",
        "country_code": "JP",
        "country_name": "Japan",
        "exchange": "TSE-SYN",
        "currency": "USD",
        "market_cap_usd_billions": 41.7,
        "domestic_revenue_share_pct": 44.0,
        "export_dependency_pct": 56.0,
        "regulatory_sensitivity": "MODERATE",
        "business_summary": (
            "Synthetic lithography and silicon-photonics tooling supplier in Kyoto "
            "benefiting from domestic semiconductor subsidies and stable governance."
        ),
        "price_seed": {
            "start_price": 118.0,
            "daily_drift": 0.0024,
            "wave_amp": 6.5,
            "wave_period": 16.0,
            "base_volume": 1_450_000,
            "volume_surge_last_5d": 1.18,
        },
    },
    "DEAX": {
        "ticker": "DEAX",
        "company_name": "RheinTech Industrial Robotics AG (Synthetic)",
        "sector": "Industrial Automation",
        "country_code": "DE",
        "country_name": "Germany",
        "exchange": "XETRA-SYN",
        "currency": "USD",
        "market_cap_usd_billions": 29.5,
        "domestic_revenue_share_pct": 39.0,
        "export_dependency_pct": 61.0,
        "regulatory_sensitivity": "MODERATE",
        "business_summary": (
            "Synthetic factory robotics company in Stuttgart navigating EU energy costs, "
            "industrial labor negotiations, and export-control alignment."
        ),
        "price_seed": {
            "start_price": 95.0,
            "daily_drift": -0.0004,
            "wave_amp": 3.0,
            "wave_period": 12.0,
            "base_volume": 1_120_000,
            "volume_surge_last_5d": 0.96,
        },
    },
    "USCX": {
        "ticker": "USCX",
        "company_name": "Cascade Cloud Logistics Inc. (Synthetic)",
        "sector": "Enterprise Software",
        "country_code": "US",
        "country_name": "United States",
        "exchange": "NASDAQ-SYN",
        "currency": "USD",
        "market_cap_usd_billions": 53.0,
        "domestic_revenue_share_pct": 71.0,
        "export_dependency_pct": 29.0,
        "regulatory_sensitivity": "LOW",
        "business_summary": (
            "Synthetic supply-chain analytics SaaS provider based in Seattle with recurring "
            "enterprise contracts and moderate interest-rate valuation sensitivity."
        ),
        "price_seed": {
            "start_price": 142.0,
            "daily_drift": 0.0019,
            "wave_amp": 6.8,
            "wave_period": 15.0,
            "base_volume": 2_950_000,
            "volume_surge_last_5d": 1.12,
        },
    },
}


SYNTHETIC_COUNTRIES: dict[str, dict[str, Any]] = {
    "NO": {
        "country_code": "NO",
        "country_name": "Norway",
        "political_stability_index": 91.0,
        "social_cohesion_index": 89.0,
        "policy_predictability_index": 90.0,
        "inflation_yoy_pct": 2.4,
        "central_bank_rate_pct": 3.75,
        "sovereign_risk_tier": "LOW",
        "election_within_180_days": False,
        "favorable_sectors": {"Renewable Energy", "Enterprise Software"},
        "adverse_sectors": set(),
        "recent_events": [
            {
                "date": "2026-11-18",
                "category": "REGULATORY_POLICY",
                "headline": (
                    "Parliament approves multi-year offshore grid co-investment framework "
                    "with bipartisan backing (synthetic)."
                ),
                "impact_direction": "TAILWIND",
                "severity_score": 0.78,
            },
            {
                "date": "2026-11-29",
                "category": "MONETARY_FISCAL",
                "headline": (
                    "Central bank signals stable policy rates amid anchored 2.4% inflation "
                    "(synthetic)."
                ),
                "impact_direction": "TAILWIND",
                "severity_score": 0.55,
            },
        ],
        "context_summary": (
            "High institutional stability, strong social consensus, and predictable green "
            "industrial policy create a constructive macro backdrop for domestic equities."
        ),
    },
    "MX": {
        "country_code": "MX",
        "country_name": "Mexico",
        "political_stability_index": 41.0,
        "social_cohesion_index": 44.0,
        "policy_predictability_index": 34.0,
        "inflation_yoy_pct": 5.3,
        "central_bank_rate_pct": 9.25,
        "sovereign_risk_tier": "CRITICAL",
        "election_within_180_days": True,
        "favorable_sectors": set(),
        "adverse_sectors": {"Industrial Manufacturing", "Materials & Mining"},
        "recent_events": [
            {
                "date": "2026-11-22",
                "category": "TRADE_TARIFF",
                "headline": (
                    "Draft cross-border tariff renegotiation triggers sudden export-duty "
                    "uncertainty for industrial corridors (synthetic)."
                ),
                "impact_direction": "HEADWIND",
                "severity_score": 0.92,
            },
            {
                "date": "2026-11-30",
                "category": "SOCIAL_UNREST",
                "headline": (
                    "Regional transport and industrial union protests disrupt northern "
                    "freight corridors ahead of midterm legislative votes (synthetic)."
                ),
                "impact_direction": "HEADWIND",
                "severity_score": 0.85,
            },
            {
                "date": "2026-12-03",
                "category": "REGULATORY_POLICY",
                "headline": (
                    "Proposed judicial & energy-permitting overhaul stalls private grid "
                    "interconnection approvals (synthetic)."
                ),
                "impact_direction": "HEADWIND",
                "severity_score": 0.88,
            },
        ],
        "context_summary": (
            "Critical near-term political and social headwinds: trade-tariff renegotiation, "
            "freight-corridor labor protests, and pre-election regulatory uncertainty sharply "
            "elevate downside gap risk despite strong near-term price momentum."
        ),
    },
    "BR": {
        "country_code": "BR",
        "country_name": "Brazil",
        "political_stability_index": 53.0,
        "social_cohesion_index": 51.0,
        "policy_predictability_index": 48.0,
        "inflation_yoy_pct": 5.1,
        "central_bank_rate_pct": 11.25,
        "sovereign_risk_tier": "ELEVATED",
        "election_within_180_days": False,
        "favorable_sectors": {"Renewable Energy"},
        "adverse_sectors": {"Materials & Mining"},
        "recent_events": [
            {
                "date": "2026-11-15",
                "category": "MONETARY_FISCAL",
                "headline": (
                    "Fiscal-deficit debate pushes sovereign bond yields higher and keeps "
                    "benchmark policy rates restrictive at 11.25% (synthetic)."
                ),
                "impact_direction": "HEADWIND",
                "severity_score": 0.76,
            },
            {
                "date": "2026-11-28",
                "category": "LABOR_DEMOGRAPHICS",
                "headline": (
                    "Port and rail labor stoppages delay bulk mineral export shipments "
                    "by 10-14 days (synthetic)."
                ),
                "impact_direction": "HEADWIND",
                "severity_score": 0.72,
            },
        ],
        "context_summary": (
            "Elevated sovereign and fiscal risk combined with restrictive interest rates "
            "and logistics labor friction weigh on capital-intensive domestic exporters."
        ),
    },
    "JP": {
        "country_code": "JP",
        "country_name": "Japan",
        "political_stability_index": 84.0,
        "social_cohesion_index": 86.0,
        "policy_predictability_index": 82.0,
        "inflation_yoy_pct": 2.3,
        "central_bank_rate_pct": 0.75,
        "sovereign_risk_tier": "LOW",
        "election_within_180_days": False,
        "favorable_sectors": {"Semiconductors", "Industrial Automation"},
        "adverse_sectors": set(),
        "recent_events": [
            {
                "date": "2026-11-12",
                "category": "REGULATORY_POLICY",
                "headline": (
                    "Ministry of Industry extends next-gen semiconductor capital grants "
                    "through 2029 (synthetic)."
                ),
                "impact_direction": "TAILWIND",
                "severity_score": 0.81,
            },
            {
                "date": "2026-12-01",
                "category": "MONETARY_FISCAL",
                "headline": (
                    "Gradual monetary normalization remains well-telegraphed with low "
                    "social friction (synthetic)."
                ),
                "impact_direction": "NEUTRAL",
                "severity_score": 0.35,
            },
        ],
        "context_summary": (
            "Strong institutional continuity, high social stability, and targeted domestic "
            "semiconductor subsidies support constructive medium-term equity positioning."
        ),
    },
    "DE": {
        "country_code": "DE",
        "country_name": "Germany",
        "political_stability_index": 72.0,
        "social_cohesion_index": 68.0,
        "policy_predictability_index": 66.0,
        "inflation_yoy_pct": 2.6,
        "central_bank_rate_pct": 3.00,
        "sovereign_risk_tier": "MODERATE",
        "election_within_180_days": True,
        "favorable_sectors": {"Renewable Energy"},
        "adverse_sectors": {"Industrial Automation"},
        "recent_events": [
            {
                "date": "2026-11-19",
                "category": "ELECTION_CYCLE",
                "headline": (
                    "Coalition budget negotiations ahead of snap parliamentary elections "
                    "delay industrial electricity-subsidy renewal (synthetic)."
                ),
                "impact_direction": "HEADWIND",
                "severity_score": 0.64,
            },
            {
                "date": "2026-12-02",
                "category": "LABOR_DEMOGRAPHICS",
                "headline": (
                    "Metalworking union reaches interim 18-month wage compromise, averting "
                    "prolonged factory walkouts (synthetic)."
                ),
                "impact_direction": "TAILWIND",
                "severity_score": 0.48,
            },
        ],
        "context_summary": (
            "Moderate macro-political backdrop: institutional resilience remains intact, "
            "but coalition election uncertainty and industrial energy policy debates argue "
            "for patience rather than aggressive accumulation."
        ),
    },
    "US": {
        "country_code": "US",
        "country_name": "United States",
        "political_stability_index": 76.0,
        "social_cohesion_index": 64.0,
        "policy_predictability_index": 71.0,
        "inflation_yoy_pct": 2.7,
        "central_bank_rate_pct": 4.25,
        "sovereign_risk_tier": "LOW",
        "election_within_180_days": False,
        "favorable_sectors": {"Enterprise Software", "Semiconductors"},
        "adverse_sectors": set(),
        "recent_events": [
            {
                "date": "2026-11-20",
                "category": "MONETARY_FISCAL",
                "headline": (
                    "Federal Reserve maintains data-dependent rate path as core services "
                    "inflation cools gradually (synthetic)."
                ),
                "impact_direction": "NEUTRAL",
                "severity_score": 0.42,
            },
            {
                "date": "2026-12-01",
                "category": "REGULATORY_POLICY",
                "headline": (
                    "Federal cloud modernization procurement budget expands 9% YoY "
                    "(synthetic)."
                ),
                "impact_direction": "TAILWIND",
                "severity_score": 0.62,
            },
        ],
        "context_summary": (
            "Deep capital markets and low sovereign risk support software equities, though "
            "social polarization and episodic fiscal-ceiling headlines introduce short-term "
            "volatility."
        ),
    },
}


def generate_synthetic_ohlcv(
    ticker: str,
    lookback_days: int = 60,
    as_of_date: date | None = None,
) -> list[SyntheticBar]:
    """Deterministically generate synthetic daily OHLCV bars for a supported ticker.

    Uses closed-form trend + harmonic oscillations so tests and golden evals are
    100% reproducible without external network dependencies.
    """
    profile = SYNTHETIC_COMPANIES[ticker]
    seed = profile["price_seed"]
    end_date = as_of_date or date(2026, 12, 4)

    # Generate 90 trading sessions and slice the requested lookback window.
    total_sessions = max(90, lookback_days)
    trading_dates: list[date] = []
    cursor = end_date
    while len(trading_dates) < total_sessions:
        if cursor.weekday() < 5:
            trading_dates.append(cursor)
        cursor -= timedelta(days=1)
    trading_dates.reverse()

    bars: list[SyntheticBar] = []
    price = float(seed["start_price"])
    daily_drift = float(seed["daily_drift"])
    wave_amp = float(seed["wave_amp"])
    wave_period = float(seed["wave_period"])
    base_volume = int(seed["base_volume"])
    surge = float(seed["volume_surge_last_5d"])

    for idx, session_day in enumerate(trading_dates):
        prev_close = price
        harmonic = wave_amp * math.sin(2.0 * math.pi * idx / wave_period)
        prev_harmonic = wave_amp * math.sin(2.0 * math.pi * max(idx - 1, 0) / wave_period)
        delta_wave = (harmonic - prev_harmonic) * 0.35
        close_px = max(5.0, round(prev_close * (1.0 + daily_drift) + delta_wave, 2))
        open_px = round((prev_close + close_px) / 2.0, 2)
        intraday_range = round(max(0.4, abs(close_px - open_px) + close_px * 0.011), 2)
        high_px = round(max(open_px, close_px) + intraday_range * 0.55, 2)
        low_px = round(max(1.0, min(open_px, close_px) - intraday_range * 0.45), 2)

        vol_multiplier = surge if idx >= total_sessions - 5 else 1.0 + 0.12 * math.cos(idx)
        volume = int(base_volume * vol_multiplier)
        bars.append(
            SyntheticBar(
                session_date=session_day.isoformat(),
                open_usd=open_px,
                high_usd=high_px,
                low_usd=low_px,
                close_usd=close_px,
                volume=volume,
            )
        )
        price = close_px

    return bars[-lookback_days:]
