"""Company profile and domicile discovery tools with strict schemas and guided errors."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from geo_equity_advisor.data.synthetic_market_data import SYNTHETIC_COMPANIES
from geo_equity_advisor.schemas.models import (
    CompanyProfileInput,
    CompanyProfileOutput,
    CompanySummaryItem,
    SupportedEquitiesOutput,
    ToolRecoveryError,
)


def list_supported_synthetic_equities() -> dict[str, Any]:
    """List every synthetic company available in the Geo-Equity Advisor catalog.

    Call this tool whenever the user asks which stocks or countries are supported,
    or as a recovery step when a requested ticker is not found in the synthetic
    educational dataset.

    Returns:
        dict[str, Any]: JSON-serializable `SupportedEquitiesOutput` payload with:
            - status: Always `"success"`.
            - disclaimer: Educational synthetic-data compliance notice.
            - equities: List of objects containing `ticker`, `company_name`,
              `sector`, `country_code`, `country_name`, and `exchange`.
    """
    items = [
        CompanySummaryItem(
            ticker=company["ticker"],
            company_name=company["company_name"],
            sector=company["sector"],
            country_code=company["country_code"],
            country_name=company["country_name"],
            exchange=company["exchange"],
        )
        for company in SYNTHETIC_COMPANIES.values()
    ]
    return SupportedEquitiesOutput(equities=items).model_dump(mode="json")


def fetch_company_profile_and_domicile(ticker: str) -> dict[str, Any]:
    """Retrieve a synthetic company's corporate profile, sector, and country domicile.

    Use this tool BEFORE fetching country political/social context so you have the
    verified ISO 3166-1 alpha-2 `country_code`, `sector`, `domestic_revenue_share_pct`,
    `export_dependency_pct`, and `regulatory_sensitivity`.

    Args:
        ticker: Uppercase equity symbol between 2 and 6 letters (e.g., `"NRDX"`,
            `"SOLX"`, `"BRVX"`, `"JPQX"`, `"DEAX"`, `"USCX"`). A leading `$` sign
            is stripped automatically.

    Returns:
        dict[str, Any]: Either a validated `CompanyProfileOutput` dictionary
        (`status="success"`) or a guided `ToolRecoveryError` dictionary
        (`status="error"`) with explicit `recovery_instructions` and `valid_options`.
    """
    supported = sorted(SYNTHETIC_COMPANIES.keys())
    try:
        validated = CompanyProfileInput.model_validate({"ticker": ticker})
    except ValidationError as exc:
        return ToolRecoveryError(
            error_code="INVALID_TICKER_FORMAT",
            message=f"Ticker '{ticker}' failed schema validation: {exc.errors()[0]['msg']}.",
            recovery_instructions=(
                "Provide a valid 2-6 letter alphabetic ticker symbol from `valid_options`, "
                "or call `list_supported_synthetic_equities` to help the user pick a company."
            ),
            valid_options=supported,
            retryable=True,
        ).model_dump(mode="json")

    record = SYNTHETIC_COMPANIES.get(validated.ticker)
    if record is None:
        return ToolRecoveryError(
            error_code="TICKER_NOT_FOUND",
            message=(
                f"Ticker '{validated.ticker}' is not present in the synthetic educational "
                "equity catalog."
            ),
            recovery_instructions=(
                "Inform the user that this agent operates on a strictly synthetic demo "
                "catalog for safety, call `list_supported_synthetic_equities`, and ask "
                "which supported ticker from `valid_options` they want analyzed."
            ),
            valid_options=supported,
            retryable=True,
        ).model_dump(mode="json")

    output = CompanyProfileOutput(
        ticker=record["ticker"],
        company_name=record["company_name"],
        sector=record["sector"],
        country_code=record["country_code"],
        country_name=record["country_name"],
        exchange=record["exchange"],
        currency=record["currency"],
        market_cap_usd_billions=record["market_cap_usd_billions"],
        domestic_revenue_share_pct=record["domestic_revenue_share_pct"],
        export_dependency_pct=record["export_dependency_pct"],
        regulatory_sensitivity=record["regulatory_sensitivity"],
        business_summary=record["business_summary"],
    )
    return output.model_dump(mode="json")
