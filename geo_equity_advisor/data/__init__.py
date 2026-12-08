"""Synthetic educational equity and geopolitical data catalog."""

from geo_equity_advisor.data.synthetic_market_data import (
    SYNTHETIC_COMPANIES,
    SYNTHETIC_COUNTRIES,
    generate_synthetic_ohlcv,
)

__all__ = [
    "SYNTHETIC_COMPANIES",
    "SYNTHETIC_COUNTRIES",
    "generate_synthetic_ohlcv",
]
