"""Non-directional relative-volume evidence with explicit measurement type."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from .models import Candle

VolumeMeasure = Literal["volume", "tick_volume"]


@dataclass(frozen=True, slots=True)
class VolumeActivity:
    """One closed candle's activity compared with prior same-series measurements."""

    observed_at: datetime
    measure: VolumeMeasure
    value: float | None
    baseline: float | None
    relative_value: float | None
    status: str
    source: str | None


def detect_relative_volume(
    candles: Sequence[Candle],
    *,
    as_of: datetime,
    measure: VolumeMeasure = "volume",
    lookback: int = 20,
    elevated_multiple: float = 1.5,
) -> tuple[VolumeActivity, ...]:
    """Compare a candle with prior bars using only one explicitly chosen measure.

    Tick counts and provider-reported volume are never mixed. Missing values
    remain unavailable; a zero baseline never produces an infinite ratio.
    Elevated activity is not directional and is not proof of institutional flow.
    """
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    if measure not in ("volume", "tick_volume"):
        raise ValueError("measure must be 'volume' or 'tick_volume'")
    if lookback < 1 or not math.isfinite(elevated_multiple) or elevated_multiple <= 0:
        raise ValueError("lookback and elevated_multiple must be positive")
    if not candles:
        raise ValueError("at least one candle is required")

    symbol, timeframe = candles[0].symbol, candles[0].timeframe
    previous_open: datetime | None = None
    previous_close: datetime | None = None
    values: list[float | None] = []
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
        value = getattr(candle, measure)
        if value is not None and (not math.isfinite(value) or value < 0):
            raise ValueError(f"{measure} must be finite and non-negative")
        values.append(value)
        previous_open, previous_close = candle.opened_at, candle.closed_at

    results: list[VolumeActivity] = []
    for index in range(lookback, len(candles)):
        value = values[index]
        baseline_values = values[index - lookback:index]
        if value is None or any(item is None for item in baseline_values):
            results.append(VolumeActivity(
                candles[index].closed_at, measure, value, None, None,
                "UNAVAILABLE", candles[index].volume_source,
            ))
            continue
        baseline = sum(item for item in baseline_values if item is not None) / lookback
        if baseline <= 0:
            results.append(VolumeActivity(
                candles[index].closed_at, measure, value, baseline, None,
                "ZERO_BASELINE", candles[index].volume_source,
            ))
            continue
        relative = value / baseline
        results.append(VolumeActivity(
            candles[index].closed_at, measure, value, baseline, relative,
            "ELEVATED" if relative >= elevated_multiple else "NORMAL",
            candles[index].volume_source,
        ))
    return tuple(results)
