"""Causal pivot-point calculations from an explicitly completed source candle.

These are descriptive price levels, not trade signals. The caller is responsible
for selecting the correct prior completed session/period candle from SILENT CORE.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
import math

from .models import Candle


class PivotMethod(StrEnum):
    CLASSIC = "CLASSIC"
    FIBONACCI = "FIBONACCI"
    CAMARILLA = "CAMARILLA"
    WOODIE = "WOODIE"
    DEMARK = "DEMARK"


@dataclass(frozen=True, slots=True)
class PivotLevels:
    """Pivot levels calculated from one completed source candle."""

    method: PivotMethod
    symbol: str
    source_timeframe: str
    source_opened_at: datetime
    source_closed_at: datetime
    pp: float
    r1: float
    r2: float | None
    r3: float | None
    s1: float
    s2: float | None
    s3: float | None
    r4: float | None
    s4: float | None


def calculate_pivot_levels(
    previous: Candle,
    *,
    as_of: datetime,
    method: PivotMethod = PivotMethod.CLASSIC,
) -> PivotLevels:
    """Calculate pivot levels using only a prior completed OHLC candle.

    `as_of` is the information cutoff. The source candle must have closed no
    later than this instant. For daily/weekly session pivots, callers must pass
    the previous completed daily/weekly candle, not a forming candle.
    """
    if not previous.is_timezone_aware:
        raise ValueError("source candle timestamps must be timezone-aware")
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    if previous.closed_at > as_of:
        raise ValueError("source candle is not closed at the requested as_of time")
    if previous.opened_at >= previous.closed_at:
        raise ValueError("source candle must have a positive duration")

    values = (previous.open, previous.high, previous.low, previous.close)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("OHLC values must be finite")
    if previous.high < max(previous.open, previous.close, previous.low):
        raise ValueError("high must be >= open, close, and low")
    if previous.low > min(previous.open, previous.close, previous.high):
        raise ValueError("low must be <= open, close, and high")

    high, low, close, open_price = (
        previous.high,
        previous.low,
        previous.close,
        previous.open,
    )
    price_range = high - low

    if method == PivotMethod.CLASSIC:
        pp = (high + low + close) / 3.0
        r1, s1 = 2.0 * pp - low, 2.0 * pp - high
        r2, s2 = pp + price_range, pp - price_range
        r3 = high + 2.0 * (pp - low)
        s3 = low - 2.0 * (high - pp)
        r4 = s4 = None
    elif method == PivotMethod.FIBONACCI:
        pp = (high + low + close) / 3.0
        r1, s1 = pp + 0.382 * price_range, pp - 0.382 * price_range
        r2, s2 = pp + 0.618 * price_range, pp - 0.618 * price_range
        r3, s3 = pp + price_range, pp - price_range
        r4 = s4 = None
    elif method == PivotMethod.CAMARILLA:
        pp = (high + low + close) / 3.0
        r1, s1 = close + price_range * (1.0833 / 12.0), close - price_range * (1.0833 / 12.0)
        r2, s2 = close + price_range * (1.1666 / 12.0), close - price_range * (1.1666 / 12.0)
        r3, s3 = close + price_range * (1.25 / 12.0), close - price_range * (1.25 / 12.0)
        r4, s4 = close + price_range * (1.5 / 12.0), close - price_range * (1.5 / 12.0)
    elif method == PivotMethod.WOODIE:
        pp = (high + low + 2.0 * close) / 4.0
        r1, s1 = 2.0 * pp - low, 2.0 * pp - high
        r2, s2 = pp + price_range, pp - price_range
        r3 = high + 2.0 * (pp - low)
        s3 = low - 2.0 * (high - pp)
        r4 = s4 = None
    elif method == PivotMethod.DEMARK:
        if close < open_price:
            x = high + 2.0 * low + close
        elif close > open_price:
            x = 2.0 * high + low + close
        else:
            x = high + low + 2.0 * close
        pp = x / 4.0
        r1, s1 = x / 2.0 - low, x / 2.0 - high
        r2 = s2 = r3 = s3 = r4 = s4 = None
    else:
        raise ValueError(f"unsupported pivot method: {method}")

    levels = (pp, r1, s1)
    optional_levels = (r2, s2, r3, s3, r4, s4)
    if not all(math.isfinite(value) for value in levels):
        raise ValueError("pivot calculation produced a non-finite level")
    if not all(value is None or math.isfinite(value) for value in optional_levels):
        raise ValueError("pivot calculation produced a non-finite optional level")

    return PivotLevels(
        method=method,
        symbol=previous.symbol,
        source_timeframe=previous.timeframe,
        source_opened_at=previous.opened_at,
        source_closed_at=previous.closed_at,
        pp=pp,
        r1=r1,
        r2=r2,
        r3=r3,
        s1=s1,
        s2=s2,
        s3=s3,
        r4=r4,
        s4=s4,
    )


@dataclass(frozen=True, slots=True)
class TradePlan:
    """Geometric trade plan built from externally confirmed price levels."""

    direction: str
    entry: float
    stop_loss: float
    tp1: float
    tp2: float
    risk_per_unit: float
    reward_risk_tp1: float
    reward_risk_tp2: float


def build_trade_plan(
    *,
    direction: str,
    entry: float,
    stop_loss: float,
    target_levels: tuple[float, ...],
    minimum_reward_risk: float = 1.0,
) -> TradePlan | None:
    """Select the two nearest valid targets beyond entry in trade direction.

    This helper does not discover entries, stops, or targets. Those must come
    from confirmed market structure/pivot evidence. Returns None if geometry
    is invalid or fewer than two targets meet the requested reward/risk.
    """
    if direction not in {"LONG", "SHORT"}:
        raise ValueError("direction must be LONG or SHORT")
    numbers = (entry, stop_loss, minimum_reward_risk, *target_levels)
    if not all(math.isfinite(value) for value in numbers):
        raise ValueError("trade-plan values must be finite")
    if entry <= 0 or stop_loss <= 0 or minimum_reward_risk <= 0:
        raise ValueError("entry, stop_loss, and minimum_reward_risk must be positive")

    risk = entry - stop_loss if direction == "LONG" else stop_loss - entry
    if risk <= 0:
        return None

    if direction == "LONG":
        candidates = sorted({level for level in target_levels if level > entry})
    else:
        candidates = sorted(
            {level for level in target_levels if level < entry}, reverse=True
        )

    qualified = [
        level
        for level in candidates
        if abs(level - entry) / risk >= minimum_reward_risk
    ]
    if len(qualified) < 2:
        return None

    tp1, tp2 = qualified[:2]
    return TradePlan(
        direction=direction,
        entry=entry,
        stop_loss=stop_loss,
        tp1=tp1,
        tp2=tp2,
        risk_per_unit=risk,
        reward_risk_tp1=abs(tp1 - entry) / risk,
        reward_risk_tp2=abs(tp2 - entry) / risk,
    )
