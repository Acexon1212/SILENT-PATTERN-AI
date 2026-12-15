"""Causal Fair Value Gap and Order Block detectors.

All evidence is derived from timezone-aware, closed OHLC candles. These are
descriptive pattern labels, not standalone trade recommendations.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from .models import Candle


@dataclass(frozen=True, slots=True)
class FairValueGap:
    direction: str
    lower: float
    upper: float
    formed_at: datetime
    confirmed_at: datetime
    first_touch_at: datetime | None
    fully_filled_at: datetime | None
    status: str


@dataclass(frozen=True, slots=True)
class OrderBlock:
    direction: str
    lower: float
    upper: float
    source_candle_at: datetime
    confirmed_at: datetime
    displacement_ratio: float
    first_mitigated_at: datetime | None
    invalidated_at: datetime | None
    status: str


def _validate(candles: Sequence[Candle], as_of: datetime) -> None:
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    if not candles:
        raise ValueError("at least one candle is required")
    symbol, timeframe = candles[0].symbol, candles[0].timeframe
    previous_open: datetime | None = None
    previous_close: datetime | None = None
    for candle in candles:
        if not candle.is_timezone_aware:
            raise ValueError("candle timestamps must be timezone-aware")
        if candle.symbol != symbol or candle.timeframe != timeframe:
            raise ValueError("candles must belong to one symbol and timeframe")
        if candle.closed_at > as_of:
            raise ValueError("forming or future candle supplied")
        if candle.opened_at >= candle.closed_at:
            raise ValueError("candle open must precede close")
        if previous_open is not None and candle.opened_at <= previous_open:
            raise ValueError("candles must be strictly chronological")
        if previous_close is not None and candle.opened_at < previous_close:
            raise ValueError("candles must not overlap")
        values = (candle.open, candle.high, candle.low, candle.close)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("OHLC values must be finite")
        for label, volume in (("volume", candle.volume), ("tick volume", candle.tick_volume)):
            if volume is not None and (not math.isfinite(volume) or volume < 0):
                raise ValueError(f"{label} must be finite and non-negative when supplied")
        if candle.low > min(candle.open, candle.close) or candle.high < max(
            candle.open, candle.close
        ) or candle.low > candle.high:
            raise ValueError("inconsistent OHLC values")
        previous_open, previous_close = candle.opened_at, candle.closed_at


def _atr(candles: Sequence[Candle], end: int, period: int) -> float | None:
    start = end - period + 1
    if start < 1:
        return None
    ranges = []
    for index in range(start, end + 1):
        candle = candles[index]
        previous_close = candles[index - 1].close
        ranges.append(max(
            candle.high - candle.low,
            abs(candle.high - previous_close),
            abs(candle.low - previous_close),
        ))
    return sum(ranges) / len(ranges)


def detect_fair_value_gaps(
    candles: Sequence[Candle], *, as_of: datetime
) -> tuple[FairValueGap, ...]:
    """Detect three-candle wick gaps; later closed bars update mitigation state."""
    _validate(candles, as_of)
    gaps: list[FairValueGap] = []
    for index in range(2, len(candles)):
        first, third = candles[index - 2], candles[index]
        direction: str | None = None
        lower = upper = 0.0
        if third.low > first.high:
            direction, lower, upper = "BULLISH", first.high, third.low
        elif third.high < first.low:
            direction, lower, upper = "BEARISH", third.high, first.low
        if direction is None:
            continue

        first_touch: datetime | None = None
        filled: datetime | None = None
        for later in candles[index + 1:]:
            overlaps = later.low <= upper and later.high >= lower
            if first_touch is None and overlaps:
                first_touch = later.closed_at
            if direction == "BULLISH" and later.low <= lower:
                filled = later.closed_at
                break
            if direction == "BEARISH" and later.high >= upper:
                filled = later.closed_at
                break
        status = "FILLED" if filled else (
            "PARTIALLY_MITIGATED" if first_touch else "ACTIVE"
        )
        gaps.append(FairValueGap(
            direction, lower, upper, third.opened_at, third.closed_at,
            first_touch, filled, status,
        ))
    return tuple(gaps)


def detect_order_blocks(
    candles: Sequence[Candle],
    *,
    as_of: datetime,
    atr_period: int = 14,
    displacement_atr_multiple: float = 1.5,
    search_back: int = 5,
) -> tuple[OrderBlock, ...]:
    """Select the nearest opposite-colour candle before directional displacement."""
    _validate(candles, as_of)
    if atr_period < 1 or search_back < 1 or displacement_atr_multiple <= 0:
        raise ValueError("period, search_back and displacement multiple must be positive")

    blocks: list[OrderBlock] = []
    for index, impulse in enumerate(candles):
        atr = _atr(candles, index, atr_period)
        if atr is None or atr <= 0:
            continue
        body_ratio = abs(impulse.close - impulse.open) / atr
        if body_ratio < displacement_atr_multiple or impulse.close == impulse.open:
            continue
        direction = "BULLISH" if impulse.close > impulse.open else "BEARISH"
        opposite = (
            (lambda candle: candle.close < candle.open)
            if direction == "BULLISH"
            else (lambda candle: candle.close > candle.open)
        )
        start = max(0, index - search_back)
        source_index = next(
            (candidate for candidate in range(index - 1, start - 1, -1)
             if opposite(candles[candidate])),
            None,
        )
        if source_index is None:
            continue
        source = candles[source_index]
        first_mitigated: datetime | None = None
        invalidated: datetime | None = None
        for later in candles[index + 1:]:
            if (
                first_mitigated is None
                and later.low <= source.high
                and later.high >= source.low
            ):
                first_mitigated = later.closed_at
            if direction == "BULLISH" and later.close < source.low:
                invalidated = later.closed_at
                break
            if direction == "BEARISH" and later.close > source.high:
                invalidated = later.closed_at
                break
        status = "INVALIDATED" if invalidated else (
            "MITIGATED" if first_mitigated else "ACTIVE"
        )
        blocks.append(OrderBlock(
            direction, source.low, source.high, source.opened_at,
            impulse.closed_at, body_ratio, first_mitigated, invalidated, status,
        ))
    return tuple(blocks)
