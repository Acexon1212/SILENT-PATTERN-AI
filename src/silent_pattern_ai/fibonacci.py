"""Fibonacci retracement levels anchored to confirmed swing structure."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from .market_structure import SwingPoint, analyze_market_structure
from .models import Candle


@dataclass(frozen=True, slots=True)
class FibonacciLevel:
    ratio: float
    price: float
    label: str


@dataclass(frozen=True, slots=True)
class FibonacciRetracement:
    direction: str
    anchor_low: float
    anchor_high: float
    low_pivot_at: datetime
    high_pivot_at: datetime
    confirmed_at: datetime
    levels: tuple[FibonacciLevel, ...]


def calculate_fibonacci_retracement(
    candles: Sequence[Candle],
    *,
    as_of: datetime,
    ratios: tuple[float, ...] = (0.236, 0.382, 0.5, 0.618, 0.786),
    left_bars: int = 2,
    right_bars: int = 2,
) -> FibonacciRetracement | None:
    """Calculate retracement levels from latest confirmed swing high and low.

    Direction is UP when the latest high pivot occurred after the latest low
    pivot; otherwise DOWN. Levels are mathematical reference prices only.
    """
    if not ratios or any(not 0 < ratio < 1 for ratio in ratios):
        raise ValueError("ratios must be non-empty and strictly between zero and one")
    structure = analyze_market_structure(
        candles, as_of=as_of, left_bars=left_bars, right_bars=right_bars
    )
    highs = [point for point in structure.swings if point.kind == "HIGH"]
    lows = [point for point in structure.swings if point.kind == "LOW"]
    if not highs or not lows:
        return None
    high, low = highs[-1], lows[-1]
    if high.price <= low.price:
        return None
    direction = "UP" if high.pivot_opened_at > low.pivot_opened_at else "DOWN"
    span = high.price - low.price
    levels = tuple(
        FibonacciLevel(
            ratio,
            high.price - span * ratio if direction == "UP"
            else low.price + span * ratio,
            f"{ratio:.3f}",
        )
        for ratio in ratios
    )
    return FibonacciRetracement(
        direction, low.price, high.price, low.pivot_opened_at,
        high.pivot_opened_at, max(low.confirmed_at, high.confirmed_at), levels,
    )


def calculate_fibonacci_from_swings(
    swings: Sequence[SwingPoint],
    *,
    as_of: datetime,
    ratios: tuple[float, ...] = (0.236, 0.382, 0.5, 0.618, 0.786),
) -> FibonacciRetracement | None:
    """Pure helper for already-confirmed swing anchors."""
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    if not ratios or any(not 0 < ratio < 1 for ratio in ratios):
        raise ValueError("ratios must be non-empty and strictly between zero and one")
    if any(point.confirmed_at > as_of for point in swings):
        raise ValueError("unconfirmed/future swing supplied")
    highs = [point for point in swings if point.kind == "HIGH"]
    lows = [point for point in swings if point.kind == "LOW"]
    if not highs or not lows:
        return None
    high, low = highs[-1], lows[-1]
    if high.price <= low.price:
        return None
    direction = "UP" if high.pivot_opened_at > low.pivot_opened_at else "DOWN"
    span = high.price - low.price
    levels = tuple(
        FibonacciLevel(ratio, high.price - span * ratio if direction == "UP"
                       else low.price + span * ratio, f"{ratio:.3f}")
        for ratio in ratios
    )
    return FibonacciRetracement(
        direction, low.price, high.price, low.pivot_opened_at,
        high.pivot_opened_at, max(low.confirmed_at, high.confirmed_at), levels,
    )
