"""Country-level political and social context analysis tool with guided errors."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from geo_equity_advisor.data.synthetic_market_data import SYNTHETIC_COUNTRIES
from geo_equity_advisor.schemas.models import (
    CountrySociopoliticalInput,
    CountrySociopoliticalOutput,
    SociopoliticalEvent,
    ToolRecoveryError,
)


def fetch_country_political_and_social_context(
    country_code: str,
    sector: str = "General",
) -> dict[str, Any]:
    """Retrieve synthetic political stability, social cohesion, and policy context for a country.

    Evaluates governance predictability, upcoming elections, central bank / inflation
    pressures, social or labor unrest, trade tariffs, and how local policies align with
    the target company's industry sector. Produces a normalized `sociopolitical_score`
    in `[-1.0, +1.0]` for `calculate_buy_sell_timing_signal`.

    Args:
        country_code: Two-letter ISO 3166-1 alpha-2 country code where the company
            is headquartered (supported: `"NO"`, `"MX"`, `"BR"`, `"JP"`, `"DE"`, `"US"`).
            Obtain this first from `fetch_company_profile_and_domicile`.
        sector: The company's industry sector (e.g., `"Renewable Energy"`,
            `"Industrial Manufacturing"`, `"Semiconductors"`), used to score
            sector-specific regulatory tailwinds or headwinds.

    Returns:
        dict[str, Any]: Either a validated `CountrySociopoliticalOutput` dictionary
        (`status="success"`) or a `ToolRecoveryError` dictionary (`status="error"`)
        with `recovery_instructions` listing supported ISO-2 country codes.
    """
    supported_codes = sorted(SYNTHETIC_COUNTRIES.keys())
    try:
        validated = CountrySociopoliticalInput.model_validate(
            {"country_code": country_code, "sector": sector}
        )
    except ValidationError as exc:
        return ToolRecoveryError(
            error_code="INVALID_COUNTRY_CODE_FORMAT",
            message=f"Country context input failed validation: {exc.errors()[0]['msg']}.",
            recovery_instructions=(
                "Pass a 2-letter ISO alpha-2 `country_code` from `valid_options` (call "
                "`fetch_company_profile_and_domicile` first if you only have a ticker)."
            ),
            valid_options=supported_codes,
            retryable=True,
        ).model_dump(mode="json")

    country = SYNTHETIC_COUNTRIES.get(validated.country_code)
    if country is None:
        return ToolRecoveryError(
            error_code="COUNTRY_NOT_IN_CATALOG",
            message=(
                f"Country code '{validated.country_code}' is not in the synthetic "
                "sociopolitical dataset."
            ),
            recovery_instructions=(
                "Check the company's verified `country_code` via "
                "`fetch_company_profile_and_domicile` and retry using one of the "
                "supported ISO-2 country codes in `valid_options`."
            ),
            valid_options=supported_codes,
            retryable=True,
        ).model_dump(mode="json")

    stability = float(country["political_stability_index"])
    cohesion = float(country["social_cohesion_index"])
    predictability = float(country["policy_predictability_index"])
    governance_avg = (stability + cohesion + predictability) / 3.0

    # Normalize governance average (0..100) into [-1.0, +1.0], centered around 60.
    base_score = (governance_avg - 60.0) / 40.0

    # Sector-policy alignment adjustment.
    if validated.sector in country["favorable_sectors"]:
        sector_alignment = "FAVORABLE"
        sector_adj = 0.22
    elif validated.sector in country["adverse_sectors"]:
        sector_alignment = "ADVERSE"
        sector_adj = -0.25
    else:
        sector_alignment = "NEUTRAL"
        sector_adj = 0.0

    # Event momentum adjustment.
    events = [SociopoliticalEvent(**ev) for ev in country["recent_events"]]
    event_adj = 0.0
    for ev in events:
        if ev.impact_direction == "TAILWIND":
            event_adj += 0.14 * ev.severity_score
        elif ev.impact_direction == "HEADWIND":
            event_adj -= 0.18 * ev.severity_score

    # Election uncertainty discount.
    election_adj = -0.12 if country["election_within_180_days"] else 0.0

    sociopolitical_score = round(
        max(-1.0, min(1.0, base_score + sector_adj + event_adj + election_adj)),
        3,
    )

    output = CountrySociopoliticalOutput(
        country_code=country["country_code"],
        country_name=country["country_name"],
        evaluated_sector=validated.sector,
        political_stability_index=stability,
        social_cohesion_index=cohesion,
        policy_predictability_index=predictability,
        inflation_yoy_pct=float(country["inflation_yoy_pct"]),
        central_bank_rate_pct=float(country["central_bank_rate_pct"]),
        sovereign_risk_tier=country["sovereign_risk_tier"],
        election_within_180_days=bool(country["election_within_180_days"]),
        sector_policy_alignment=sector_alignment,
        sociopolitical_score=sociopolitical_score,
        recent_events=events,
        context_summary=country["context_summary"],
    )
    return output.model_dump(mode="json")
