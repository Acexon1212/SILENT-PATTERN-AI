"""Causal structural zones derived from confirmed market-structure evidence.

These helpers are descriptive heuristics. They do not produce trade entries or
claim that institutional participants placed orders at the reported prices.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from .institutional import OrderBlock, detect_order_blocks
from .market_structure import analyze_market_structure
from .models import Candle


@dataclass(frozen=True, slots=True)
class BreakerBlock:
    direction: str
    lower: float
    upper: float
    source_order_block_at: datetime
    invalidated_at: datetime
    retested_at: datetime | None
    status: str


@dataclass(frozen=True, slots=True)
class MitigationBlock:
    direction: str
    lower: float
    upper: float
    source_order_block_at: datetime
    confirmed_at: datetime
    mitigated_at: datetime
    status: str


@dataclass(frozen=True, slots=True)
class DealingRange:
    low: float
    high: float
    equilibrium: float
    premium_low: float
    discount_high: float
    swing_low_at: datetime
    swing_high_at: datetime
    confirmed_at: datetime


@dataclass(frozen=True, slots=True)
class LiquidityPool:
    kind: str
    price: float
    member_pivots: tuple[datetime, ...]
    confirmed_at: datetime


def detect_breaker_blocks(
    candles: Sequence[Candle],
    *,
    as_of: datetime,
    atr_period: int = 14,
    displacement_atr_multiple: float = 1.5,
    search_back: int = 5,
) -> tuple[BreakerBlock, ...]:
    """Classify invalidated order blocks as breakers after a later zone retest.

    A bullish OB becomes a bearish breaker after a closed candle invalidates
    below its lower boundary; a later candle must retest the zone from below.
    The inverse rule defines bullish breakers. The invalidation candle itself
    cannot count as the retest.
    """
    blocks = detect_order_blocks(
        candles, as_of=as_of, atr_period=atr_period,
        displacement_atr_multiple=displacement_atr_multiple,
        search_back=search_back,
    )
    results: list[BreakerBlock] = []
    for block in blocks:
        if block.invalidated_at is None:
            continue
        invalidation_index = next(
            (i for i, candle in enumerate(candles)
             if candle.closed_at == block.invalidated_at),
            None,
        )
        if invalidation_index is None:
            continue
        retested_at = None
        for candle in candles[invalidation_index + 1:]:
            overlaps = candle.low <= block.upper and candle.high >= block.lower
            if overlaps:
                retested_at = candle.closed_at
                break
        direction = "BEARISH" if block.direction == "BULLISH" else "BULLISH"
        results.append(BreakerBlock(
            direction, block.lower, block.upper, block.source_candle_at,
            block.invalidated_at, retested_at,
            "RETESTED" if retested_at else "WAITING_FOR_RETEST",
        ))
    return tuple(results)


def classify_mitigation_blocks(
    candles: Sequence[Candle],
    *,
    as_of: datetime,
    atr_period: int = 14,
    displacement_atr_multiple: float = 1.5,
    search_back: int = 5,
) -> tuple[MitigationBlock, ...]:
    """Expose first-retested, non-invalidated OBs as mitigation candidates.

    This deliberately narrow rule is a research classification, not a claim
    that all SMC definitions use the same mitigation-block construction.
    """
    blocks = detect_order_blocks(
        candles, as_of=as_of, atr_period=atr_period,
        displacement_atr_multiple=displacement_atr_multiple,
        search_back=search_back,
    )
    results = []
    for block in blocks:
        if block.first_mitigated_at is None or block.invalidated_at is not None:
            continue
        results.append(MitigationBlock(
            block.direction, block.lower, block.upper, block.source_candle_at,
            block.confirmed_at, block.first_mitigated_at, "MITIGATED",
        ))
    return tuple(results)


def calculate_dealing_range(
    candles: Sequence[Candle],
    *,
    as_of: datetime,
    left_bars: int = 2,
    right_bars: int = 2,
) -> DealingRange | None:
    """Build premium/discount halves from the latest confirmed swing high/low."""
    structure = analyze_market_structure(
        candles, as_of=as_of, left_bars=left_bars, right_bars=right_bars
    )
    highs = [point for point in structure.swings if point.kind == "HIGH"]
    lows = [point for point in structure.swings if point.kind == "LOW"]
    if not highs or not lows:
        return None
    high = highs[-1]
    low = lows[-1]
    if high.price <= low.price:
        return None
    midpoint = (high.price + low.price) / 2
    return DealingRange(
        low.price, high.price, midpoint, midpoint, midpoint,
        low.pivot_opened_at, high.pivot_opened_at,
        max(low.confirmed_at, high.confirmed_at),
    )


def detect_liquidity_pools(
    candles: Sequence[Candle],
    *,
    as_of: datetime,
    left_bars: int = 2,
    right_bars: int = 2,
    equal_tolerance: float = 0.001,
) -> tuple[LiquidityPool, ...]:
    """Return confirmed EQH/EQL clusters as buy-side/sell-side pool candidates."""
    structure = analyze_market_structure(
        candles, as_of=as_of, left_bars=left_bars, right_bars=right_bars,
        equal_tolerance=equal_tolerance,
    )
    return tuple(
        LiquidityPool(
            "BUY_SIDE" if level.kind == "EQH" else "SELL_SIDE",
            level.price, level.members, level.confirmed_at,
        )
        for level in structure.equal_levels
    )
