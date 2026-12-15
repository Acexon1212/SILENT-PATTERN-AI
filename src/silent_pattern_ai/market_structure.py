"""Causal market-structure primitives using closed OHLC candles only.

Swing points are confirmed only after the configured right-hand bars close.
Breaks, sweeps, equal levels, zones, regime and displacement are descriptive
evidence, not standalone trade recommendations or claims of profitability.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from .models import Candle


@dataclass(frozen=True, slots=True)
class SwingPoint:
    kind: str
    price: float
    pivot_opened_at: datetime
    confirmed_at: datetime
    pivot_index: int


@dataclass(frozen=True, slots=True)
class StructureBreak:
    kind: str
    direction: str
    level: float
    occurred_at: datetime
    source_pivot_at: datetime


@dataclass(frozen=True, slots=True)
class EqualLevel:
    kind: str
    price: float
    members: tuple[datetime, ...]
    confirmed_at: datetime


@dataclass(frozen=True, slots=True)
class LiquiditySweep:
    kind: str
    level: float
    extreme: float
    occurred_at: datetime
    source_pivot_at: datetime


@dataclass(frozen=True, slots=True)
class PriceZone:
    kind: str
    lower: float
    upper: float
    touches: tuple[datetime, ...]


@dataclass(frozen=True, slots=True)
class Displacement:
    direction: str
    body_size: float
    atr: float
    ratio: float
    occurred_at: datetime


@dataclass(frozen=True, slots=True)
class MarketStructureResult:
    symbol: str
    timeframe: str
    as_of: datetime
    swings: tuple[SwingPoint, ...]
    breaks: tuple[StructureBreak, ...]
    equal_levels: tuple[EqualLevel, ...]
    sweeps: tuple[LiquiditySweep, ...]
    zones: tuple[PriceZone, ...]
    regime: str
    displacements: tuple[Displacement, ...]
    limitations: tuple[str, ...]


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
    true_ranges = []
    for index in range(start, end + 1):
        candle = candles[index]
        previous_close = candles[index - 1].close
        true_ranges.append(
            max(
                candle.high - candle.low,
                abs(candle.high - previous_close),
                abs(candle.low - previous_close),
            )
        )
    return sum(true_ranges) / len(true_ranges)


def analyze_market_structure(
    candles: Sequence[Candle],
    *,
    as_of: datetime,
    left_bars: int = 2,
    right_bars: int = 2,
    equal_tolerance: float = 0.001,
    zone_tolerance: float = 0.002,
    atr_period: int = 14,
    displacement_atr_multiple: float = 1.5,
) -> MarketStructureResult:
    """Analyze a single closed-candle series without using future information.

    Tolerances are relative fractions of the compared price (0.001 = 0.1%).
    A swing at index i is not emitted until i + right_bars has closed.
    """
    _validate(candles, as_of)
    if left_bars < 1 or right_bars < 1 or atr_period < 1:
        raise ValueError("left_bars, right_bars and atr_period must be positive")
    if equal_tolerance < 0 or zone_tolerance < 0 or displacement_atr_multiple <= 0:
        raise ValueError("tolerances must be non-negative and displacement multiple positive")

    swings: list[SwingPoint] = []
    for index in range(left_bars, len(candles) - right_bars):
        candidate = candles[index]
        left = candles[index - left_bars : index]
        right = candles[index + 1 : index + right_bars + 1]
        if all(candidate.high > bar.high for bar in (*left, *right)):
            swings.append(
                SwingPoint("HIGH", candidate.high, candidate.opened_at,
                           right[-1].closed_at, index)
            )
        if all(candidate.low < bar.low for bar in (*left, *right)):
            swings.append(
                SwingPoint("LOW", candidate.low, candidate.opened_at,
                           right[-1].closed_at, index)
            )
    swings.sort(key=lambda point: (point.confirmed_at, point.pivot_index, point.kind))

    breaks: list[StructureBreak] = []
    last_high: SwingPoint | None = None
    last_low: SwingPoint | None = None
    broken_highs: set[int] = set()
    broken_lows: set[int] = set()
    trend = "UNKNOWN"
    for index, candle in enumerate(candles):
        available = [point for point in swings if point.confirmed_at <= candle.closed_at]
        highs = [point for point in available if point.kind == "HIGH"]
        lows = [point for point in available if point.kind == "LOW"]
        if highs:
            last_high = highs[-1]
        if lows:
            last_low = lows[-1]
        if last_high and last_high.pivot_index not in broken_highs and candle.close > last_high.price:
            kind = "BOS" if trend in ("BULLISH", "UNKNOWN") else "CHoCH"
            breaks.append(StructureBreak(kind, "BULLISH", last_high.price,
                                         candle.closed_at, last_high.pivot_opened_at))
            broken_highs.add(last_high.pivot_index)
            trend = "BULLISH"
        if last_low and last_low.pivot_index not in broken_lows and candle.close < last_low.price:
            kind = "BOS" if trend in ("BEARISH", "UNKNOWN") else "CHoCH"
            breaks.append(StructureBreak(kind, "BEARISH", last_low.price,
                                         candle.closed_at, last_low.pivot_opened_at))
            broken_lows.add(last_low.pivot_index)
            trend = "BEARISH"

    equal_levels: list[EqualLevel] = []
    for kind in ("HIGH", "LOW"):
        points = [point for point in swings if point.kind == kind]
        groups: list[list[SwingPoint]] = []
        for point in points:
            group = next(
                (items for items in groups
                 if abs(point.price - sum(p.price for p in items) / len(items))
                 <= max(point.price, 1e-12) * equal_tolerance),
                None,
            )
            if group is None:
                groups.append([point])
            else:
                group.append(point)
        for group in groups:
            if len(group) >= 2:
                equal_levels.append(
                    EqualLevel("EQH" if kind == "HIGH" else "EQL",
                               sum(p.price for p in group) / len(group),
                               tuple(p.pivot_opened_at for p in group),
                               max(p.confirmed_at for p in group))
                )

    sweeps: list[LiquiditySweep] = []
    for index, candle in enumerate(candles):
        available = [point for point in swings if point.confirmed_at < candle.closed_at]
        prior_highs = [point for point in available if point.kind == "HIGH"]
        prior_lows = [point for point in available if point.kind == "LOW"]
        if prior_highs:
            level = prior_highs[-1]
            if candle.high > level.price and candle.close < level.price:
                sweeps.append(LiquiditySweep("BUY_SIDE", level.price, candle.high,
                                             candle.closed_at, level.pivot_opened_at))
        if prior_lows:
            level = prior_lows[-1]
            if candle.low < level.price and candle.close > level.price:
                sweeps.append(LiquiditySweep("SELL_SIDE", level.price, candle.low,
                                             candle.closed_at, level.pivot_opened_at))

    zones: list[PriceZone] = []
    for kind in ("HIGH", "LOW"):
        points = [point for point in swings if point.kind == kind]
        clusters: list[list[SwingPoint]] = []
        for point in points:
            cluster = next(
                (items for items in clusters
                 if abs(point.price - sum(p.price for p in items) / len(items))
                 <= max(point.price, 1e-12) * zone_tolerance),
                None,
            )
            if cluster is None:
                clusters.append([point])
            else:
                cluster.append(point)
        for cluster in clusters:
            zones.append(
                PriceZone("RESISTANCE" if kind == "HIGH" else "SUPPORT",
                          min(p.price for p in cluster), max(p.price for p in cluster),
                          tuple(p.pivot_opened_at for p in cluster))
            )

    displacements: list[Displacement] = []
    for index, candle in enumerate(candles):
        atr = _atr(candles, index, atr_period)
        if atr is None or atr <= 0:
            continue
        body = abs(candle.close - candle.open)
        ratio = body / atr
        if ratio >= displacement_atr_multiple:
            displacements.append(
                Displacement("BULLISH" if candle.close > candle.open else "BEARISH",
                             body, atr, ratio, candle.closed_at)
            )

    regime = trend
    if len(breaks) >= 2 and breaks[-1].direction != breaks[-2].direction:
        regime = "TRANSITIONING"
    if not breaks:
        regime = "RANGE_OR_UNCONFIRMED"

    return MarketStructureResult(
        candles[0].symbol, candles[0].timeframe, as_of, tuple(swings), tuple(breaks),
        tuple(equal_levels), tuple(sweeps), tuple(zones), regime, tuple(displacements),
        ("Swing points are delayed until right-hand confirmation bars close.",
         "BOS/CHoCH uses candle closes; wick-only breaks do not qualify.",
         "Equal-level and zone clustering use configurable relative-price tolerances.",
         "Displacement uses simple rolling ATR; volume/order-flow confirmation is not inferred.",
         "These structural labels are not entry signals or evidence of profitability."),
    )
