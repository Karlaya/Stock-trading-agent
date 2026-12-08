"""Historical OHLCV & technical momentum analytics tool with strict JSON schemas."""

from __future__ import annotations

import math
from typing import Any

from pydantic import ValidationError

from geo_equity_advisor.data.synthetic_market_data import (
    SYNTHETIC_COMPANIES,
    generate_synthetic_ohlcv,
)
from geo_equity_advisor.schemas.models import (
    HistoricalPriceInput,
    HistoricalTechnicalsOutput,
    ToolRecoveryError,
)


def _ema_series(values: list[float], span: int) -> list[float]:
    """Compute an exponential moving average series."""
    alpha = 2.0 / (span + 1.0)
    ema = [values[0]]
    for price in values[1:]:
        ema.append(alpha * price + (1.0 - alpha) * ema[-1])
    return ema


def _compute_rsi_14(closes: list[float]) -> float:
    """Compute Wilder-style 14-period Relative Strength Index (0-100)."""
    if len(closes) < 15:
        return 50.0
    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    recent = deltas[-14:]
    avg_gain = sum(max(d, 0.0) for d in recent) / 14.0
    avg_loss = sum(abs(min(d, 0.0)) for d in recent) / 14.0
    if avg_loss == 0.0:
        return 100.0 if avg_gain > 0.0 else 50.0
    rs = avg_gain / avg_loss
    return round(100.0 - (100.0 / (1.0 + rs)), 2)


def fetch_historical_equity_ohlcv_and_technicals(
    ticker: str,
    lookback_days: int = 60,
) -> dict[str, Any]:
    """Fetch synthetic historical daily prices and compute quantitative technical indicators.

    Computes SMA-20, SMA-50, 14-day RSI, MACD (12/26/9), annualized volatility,
    maximum drawdown, volume momentum ratio, trend regime, and a normalized
    `technical_score` in `[-1.0, +1.0]` used by `calculate_buy_sell_timing_signal`.

    Args:
        ticker: Uppercase equity symbol present in the synthetic catalog
            (e.g., `"NRDX"`, `"SOLX"`, `"BRVX"`, `"JPQX"`, `"DEAX"`, `"USCX"`).
        lookback_days: Number of trailing synthetic trading sessions to evaluate.
            Must be an integer between 14 and 90 inclusive (default: 60).

    Returns:
        dict[str, Any]: Either a validated `HistoricalTechnicalsOutput` dictionary
        (`status="success"`) or a `ToolRecoveryError` dictionary (`status="error"`)
        with clear `recovery_instructions` for parameter correction.
    """
    supported = sorted(SYNTHETIC_COMPANIES.keys())
    try:
        validated = HistoricalPriceInput.model_validate(
            {"ticker": ticker, "lookback_days": lookback_days}
        )
    except ValidationError as exc:
        return ToolRecoveryError(
            error_code="INVALID_HISTORICAL_QUERY_PARAMS",
            message=f"Historical price arguments failed validation: {exc.errors()[0]['msg']}.",
            recovery_instructions=(
                "Ensure `ticker` is a 2-6 letter symbol from `valid_options` and "
                "`lookback_days` is an integer between 14 and 90 (recommended: 60), "
                "then retry `fetch_historical_equity_ohlcv_and_technicals`."
            ),
            valid_options=supported,
            retryable=True,
        ).model_dump(mode="json")

    if validated.ticker not in SYNTHETIC_COMPANIES:
        return ToolRecoveryError(
            error_code="TICKER_NOT_FOUND",
            message=f"No synthetic OHLCV price history exists for ticker '{validated.ticker}'.",
            recovery_instructions=(
                "Call `list_supported_synthetic_equities` and ask the user to choose a "
                "supported ticker from `valid_options`."
            ),
            valid_options=supported,
            retryable=True,
        ).model_dump(mode="json")

    bars = generate_synthetic_ohlcv(validated.ticker, lookback_days=validated.lookback_days)
    closes = [bar.close_usd for bar in bars]
    highs = [bar.high_usd for bar in bars]
    lows = [bar.low_usd for bar in bars]
    volumes = [bar.volume for bar in bars]

    latest_close = closes[-1]
    start_close = closes[0]
    period_return_pct = round(((latest_close - start_close) / start_close) * 100.0, 2)

    sma_20_window = closes[-min(20, len(closes)) :]
    sma_50_window = closes[-min(50, len(closes)) :]
    sma_20 = round(sum(sma_20_window) / len(sma_20_window), 2)
    sma_50 = round(sum(sma_50_window) / len(sma_50_window), 2)

    rsi_14 = _compute_rsi_14(closes)

    ema_12 = _ema_series(closes, span=12)
    ema_26 = _ema_series(closes, span=26)
    macd_series = [a - b for a, b in zip(ema_12, ema_26, strict=True)]
    signal_series = _ema_series(macd_series, span=9)
    macd_line = round(macd_series[-1], 3)
    macd_signal = round(signal_series[-1], 3)
    macd_hist = round(macd_line - macd_signal, 3)

    daily_returns = [
        (closes[i] - closes[i - 1]) / closes[i - 1] for i in range(1, len(closes))
    ]
    mean_ret = sum(daily_returns) / len(daily_returns)
    variance = sum((r - mean_ret) ** 2 for r in daily_returns) / max(len(daily_returns) - 1, 1)
    annualized_vol_pct = round(math.sqrt(variance) * math.sqrt(252.0) * 100.0, 2)

    running_peak = closes[0]
    max_dd = 0.0
    for px in closes:
        running_peak = max(running_peak, px)
        dd = (px - running_peak) / running_peak
        max_dd = min(max_dd, dd)
    max_drawdown_pct = round(max_dd * 100.0, 2)

    avg_vol_20 = sum(volumes[-min(20, len(volumes)) :]) / min(20, len(volumes))
    recent_vol_5 = sum(volumes[-5:]) / 5.0
    volume_ratio = round(recent_vol_5 / max(avg_vol_20, 1.0), 2)

    # Compute normalized technical score [-1.0, +1.0].
    score = 0.0
    observations: list[str] = []

    if latest_close > sma_20 > sma_50:
        score += 0.40
        observations.append(
            f"Bullish moving-average alignment: close (${latest_close:.2f}) > "
            f"SMA-20 (${sma_20:.2f}) > SMA-50 (${sma_50:.2f})."
        )
    elif latest_close < sma_20 < sma_50:
        score -= 0.40
        observations.append(
            f"Bearish moving-average breakdown: close (${latest_close:.2f}) < "
            f"SMA-20 (${sma_20:.2f}) < SMA-50 (${sma_50:.2f})."
        )
    else:
        observations.append(
            f"Mixed moving-average structure (close ${latest_close:.2f}, "
            f"SMA-20 ${sma_20:.2f}, SMA-50 ${sma_50:.2f})."
        )

    if macd_line > macd_signal and macd_hist > 0:
        score += 0.22
        observations.append(
            f"Positive MACD momentum (MACD {macd_line:+.3f} above signal {macd_signal:+.3f})."
        )
    elif macd_line < macd_signal and macd_hist < 0:
        score -= 0.22
        observations.append(
            f"Negative MACD momentum (MACD {macd_line:+.3f} below signal {macd_signal:+.3f})."
        )

    if 52.0 <= rsi_14 <= 68.0:
        score += 0.18
        observations.append(f"Healthy bullish RSI-14 at {rsi_14:.1f} (not yet overbought).")
    elif rsi_14 > 75.0:
        score -= 0.12
        observations.append(
            f"RSI-14 at {rsi_14:.1f} indicates overbought short-term pullback risk."
        )
    elif rsi_14 < 32.0:
        score -= 0.15
        observations.append(
            f"RSI-14 at {rsi_14:.1f} signals sustained selling pressure / oversold zone."
        )
    else:
        observations.append(f"Neutral RSI-14 reading at {rsi_14:.1f}.")

    if period_return_pct >= 8.0:
        score += 0.15
    elif period_return_pct <= -8.0:
        score -= 0.15

    if volume_ratio >= 1.15 and period_return_pct > 0:
        score += 0.08
        observations.append(
            f"Accumulation confirmed by {volume_ratio:.2f}x 5-day volume surge vs 20-day average."
        )
    elif volume_ratio >= 1.15 and period_return_pct < 0:
        score -= 0.08
        observations.append(
            f"Distribution pressure confirmed by {volume_ratio:.2f}x elevated selling volume."
        )

    technical_score = round(max(-1.0, min(1.0, score)), 3)
    if technical_score >= 0.25:
        trend_regime = "BULLISH"
    elif technical_score <= -0.25:
        trend_regime = "BEARISH"
    else:
        trend_regime = "NEUTRAL"

    output = HistoricalTechnicalsOutput(
        ticker=validated.ticker,
        lookback_days=validated.lookback_days,
        latest_close_usd=latest_close,
        period_high_usd=max(highs),
        period_low_usd=min(lows),
        period_return_pct=period_return_pct,
        sma_20_usd=sma_20,
        sma_50_usd=sma_50,
        rsi_14=rsi_14,
        macd_line=macd_line,
        macd_signal=macd_signal,
        macd_histogram=macd_hist,
        annualized_volatility_pct=annualized_vol_pct,
        max_drawdown_pct=max_drawdown_pct,
        volume_ratio_vs_20d_avg=volume_ratio,
        trend_regime=trend_regime,
        technical_score=technical_score,
        key_technical_observations=observations,
    )
    return output.model_dump(mode="json")
