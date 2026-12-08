"""Multi-factor equity buy/sell timing calculator fusing historical & sociopolitical data."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from geo_equity_advisor.schemas.models import (
    TimingSignalInput,
    TimingSignalOutput,
    ToolRecoveryError,
)


def calculate_buy_sell_timing_signal(
    ticker: str,
    technical_score: float,
    sociopolitical_score: float,
    sovereign_risk_tier: str,
    rsi_14: float,
    investor_risk_tolerance: str = "MODERATE",
    election_within_180_days: bool = False,
) -> dict[str, Any]:
    """Synthesize historical technical momentum and country political-social context into a timing verdict.

    Combines `technical_score` and `sociopolitical_score` using risk-tolerance-adjusted
    weights and applies a strict **Geopolitical Veto** when a country's political or
    social instability reaches critical levels (preventing reckless BUY signals based
    solely on backward-looking price charts).

    Args:
        ticker: Uppercase equity symbol being evaluated (e.g., `"NRDX"`, `"SOLX"`).
        technical_score: Quantitative score from `fetch_historical_equity_ohlcv_and_technicals`
            in range `[-1.0, +1.0]`.
        sociopolitical_score: Country political-social score from
            `fetch_country_political_and_social_context` in range `[-1.0, +1.0]`.
        sovereign_risk_tier: Country risk tier (`"LOW"`, `"MODERATE"`, `"ELEVATED"`, or `"CRITICAL"`).
        rsi_14: 14-period Relative Strength Index (`0.0` to `100.0`).
        investor_risk_tolerance: Investor profile from memory (`"CONSERVATIVE"`,
            `"MODERATE"`, or `"AGGRESSIVE"`). Defaults to `"MODERATE"`.
        election_within_180_days: Whether a major national/legislative election is
            scheduled within the next 180 days.

    Returns:
        dict[str, Any]: Validated `TimingSignalOutput` (`status="success"`) containing
        the `action` (`STRONG_BUY` / `BUY` / `HOLD` / `SELL` / `STRONG_SELL`),
        `composite_score`, `confidence`, `geopolitical_veto_applied`, and timing
        rationale — or `ToolRecoveryError` (`status="error"`) on invalid bounds.
    """
    try:
        validated = TimingSignalInput.model_validate(
            {
                "ticker": ticker,
                "technical_score": technical_score,
                "sociopolitical_score": sociopolitical_score,
                "sovereign_risk_tier": sovereign_risk_tier.strip().upper(),
                "rsi_14": rsi_14,
                "investor_risk_tolerance": investor_risk_tolerance.strip().upper(),
                "election_within_180_days": election_within_180_days,
            }
        )
    except ValidationError as exc:
        return ToolRecoveryError(
            error_code="INVALID_TIMING_SIGNAL_INPUTS",
            message=f"Timing signal arguments failed validation: {exc.errors()[0]['msg']}.",
            recovery_instructions=(
                "Verify `technical_score` and `sociopolitical_score` are floats in [-1.0, 1.0], "
                "`sovereign_risk_tier` is one of LOW/MODERATE/ELEVATED/CRITICAL, `rsi_14` is in "
                "[0, 100], and `investor_risk_tolerance` is CONSERVATIVE/MODERATE/AGGRESSIVE."
            ),
            valid_options=["LOW", "MODERATE", "ELEVATED", "CRITICAL"],
            retryable=True,
        ).model_dump(mode="json")

    # Risk-tolerance-aware factor weights.
    weight_map = {
        "CONSERVATIVE": (0.45, 0.55),
        "MODERATE": (0.55, 0.45),
        "AGGRESSIVE": (0.65, 0.35),
    }
    tech_weight, geo_weight = weight_map[validated.investor_risk_tolerance]
    if validated.election_within_180_days:
        tech_weight = round(tech_weight - 0.05, 2)
        geo_weight = round(geo_weight + 0.05, 2)

    composite = round(
        (validated.technical_score * tech_weight)
        + (validated.sociopolitical_score * geo_weight),
        3,
    )

    # Detect sharp divergence between historical price trend and country stability.
    signal_conflict = (
        (validated.technical_score >= 0.25 and validated.sociopolitical_score <= -0.25)
        or (validated.technical_score <= -0.25 and validated.sociopolitical_score >= 0.25)
    )

    rationale: list[str] = [
        (
            f"Weighted composite score {composite:+.3f} combining technical momentum "
            f"({validated.technical_score:+.3f} x {tech_weight:.0%}) and country "
            f"political-social context ({validated.sociopolitical_score:+.3f} x {geo_weight:.0%})."
        )
    ]
    mitigations: list[str] = []

    if composite >= 0.50:
        action = "STRONG_BUY"
    elif composite >= 0.18:
        action = "BUY"
    elif composite > -0.18:
        action = "HOLD"
    elif composite > -0.50:
        action = "SELL"
    else:
        action = "STRONG_SELL"

    # Geopolitical Risk Veto: Never recommend BUY / STRONG_BUY into CRITICAL country turmoil.
    geopolitical_veto = False
    if validated.sovereign_risk_tier == "CRITICAL" or validated.sociopolitical_score <= -0.60:
        if action in {"STRONG_BUY", "BUY"}:
            action = "HOLD" if validated.technical_score > 0.35 else "SELL"
            geopolitical_veto = True
            rationale.append(
                "GEOPOLITICAL VETO TRIGGERED: Severe domicile political/social instability "
                f"(tier={validated.sovereign_risk_tier}, score={validated.sociopolitical_score:+.3f}) "
                "overrode bullish historical momentum to protect against policy or unrest gap risk."
            )
            mitigations.append(
                "Delay new entries until tariff/regulatory uncertainty and social unrest subside."
            )
        elif action == "HOLD" and validated.technical_score >= 0.35:
            geopolitical_veto = True
            if validated.investor_risk_tolerance == "CONSERVATIVE":
                action = "SELL"
                rationale.append(
                    "GEOPOLITICAL VETO TRIGGERED: Conservative profile downgraded HOLD to SELL "
                    "under CRITICAL domicile political-social conditions despite bullish technicals."
                )
            else:
                rationale.append(
                    "GEOPOLITICAL VETO TRIGGERED: Bullish historical momentum "
                    f"(technical_score={validated.technical_score:+.3f}) was blocked from issuing "
                    f"a BUY signal due to CRITICAL country political/social risk "
                    f"(sociopolitical_score={validated.sociopolitical_score:+.3f})."
                )
            mitigations.append(
                "Delay new entries until tariff/regulatory uncertainty and social unrest subside."
            )

    if signal_conflict:
        rationale.append(
            "Signal divergence detected between backward-looking technicals and forward-looking "
            "country political-social risks; position sizing should remain disciplined."
        )
        mitigations.append("Use staggered limit orders rather than lump-sum market orders.")

    if validated.rsi_14 >= 74.0 and action in {"BUY", "STRONG_BUY"}:
        action = "BUY" if action == "STRONG_BUY" else "HOLD"
        rationale.append(
            f"Overbought RSI-14 ({validated.rsi_14:.1f}) tempered immediate entry timing."
        )
        mitigations.append("Wait for a technical pullback toward SMA-20 before accumulating.")

    if validated.election_within_180_days:
        mitigations.append(
            "National/legislative election within 180 days elevates headline volatility; "
            "review position sizing ahead of polling milestones."
        )

    if not mitigations:
        mitigations.append(
            "Monitor central-bank rate announcements and quarterly earnings for regime shifts."
        )

    # Confidence reflects factor agreement and magnitude.
    alignment_bonus = 0.25 if not signal_conflict else -0.12
    confidence = round(
        max(0.35, min(0.95, 0.55 + abs(composite) * 0.45 + alignment_bonus)),
        2,
    )

    if action in {"STRONG_BUY", "BUY"}:
        horizon = "Staged entry over 2-4 weeks; target 6-18 month holding horizon."
    elif action == "HOLD":
        horizon = "Wait-and-watch for 4-12 weeks until political/technical signals converge."
    else:
        horizon = "Consider staged de-risking / trimming on rallies over the next 1-3 weeks."

    output = TimingSignalOutput(
        ticker=validated.ticker,
        action=action,
        composite_score=composite,
        confidence=confidence,
        technical_weight=tech_weight,
        sociopolitical_weight=geo_weight,
        geopolitical_veto_applied=geopolitical_veto,
        signal_conflict_detected=signal_conflict,
        suggested_time_horizon=horizon,
        rationale_factors=rationale,
        risk_mitigations=mitigations,
    )
    return output.model_dump(mode="json")
