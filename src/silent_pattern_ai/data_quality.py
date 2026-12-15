"""Fail-closed validation for market candle input."""

from __future__ import annotations

from collections.abc import Sequence

from .models import Candle


def validate_candle(candle: Candle) -> list[str]:
    """Return all detected validation errors; an empty list means structurally valid."""
    errors: list[str] = []

    if not candle.symbol.strip():
        errors.append("symbol is empty")
    if not candle.timeframe.strip():
        errors.append("timeframe is empty")
    if not candle.is_timezone_aware:
        errors.append("timestamps must be timezone-aware")
    elif candle.closed_at <= candle.opened_at:
        errors.append("closed_at must be later than opened_at")

    values = (candle.open, candle.high, candle.low, candle.close, candle.volume)
    if any(not isinstance(value, (int, float)) for value in values):
        errors.append("OHLCV values must be numeric")
    else:
        if any(value != value or value in (float("inf"), float("-inf")) for value in values):
            errors.append("OHLCV values must be finite")
        if candle.low > candle.high:
            errors.append("low must not exceed high")
        if candle.low > min(candle.open, candle.close):
            errors.append("low must be <= open and close")
        if candle.high < max(candle.open, candle.close):
            errors.append("high must be >= open and close")
        if candle.volume < 0:
            errors.append("volume must be non-negative")

    return errors


def validate_candle_series(candles: Sequence[Candle]) -> list[str]:
    """Validate candles and chronological ordering for a single symbol/timeframe series."""
    errors: list[str] = []
    if not candles:
        return ["candle series is empty"]

    first = candles[0]
    for index, candle in enumerate(candles):
        prefix = f"candle[{index}]"
        errors.extend(f"{prefix}: {error}" for error in validate_candle(candle))
        if candle.symbol != first.symbol:
            errors.append(f"{prefix}: mixed symbols in one series")
        if candle.timeframe != first.timeframe:
            errors.append(f"{prefix}: mixed timeframes in one series")
        if index and candle.opened_at <= candles[index - 1].opened_at:
            errors.append(f"{prefix}: candles are not strictly chronological")
        if index and candle.opened_at < candles[index - 1].closed_at:
            errors.append(f"{prefix}: candle intervals overlap")

    return errors
