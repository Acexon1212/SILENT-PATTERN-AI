"""Explicit, closed-session OHLC aggregation.

Session boundaries are supplied by the caller. This module deliberately does not
guess exchange calendars, FX broker rollovers, holidays, or daylight-saving rules.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from .models import Candle


def aggregate_completed_session(
    candles: Sequence[Candle],
    *,
    session_open: datetime,
    session_close: datetime,
    as_of: datetime,
    target_timeframe: str,
    expected_source_interval: timedelta,
) -> Candle:
    """Aggregate contiguous source bars into one fully completed session candle.

    The caller must supply the instrument-specific session boundaries in an
    explicit timezone. Bars must cover the entire session exactly once, with no
    gaps, overlaps, duplicates, partial bars, or forming bars. The resulting
    candle is suitable as a prior-period input only after its close.
    """
    if not candles:
        raise ValueError("at least one source candle is required")
    for name, value in (
        ("session_open", session_open),
        ("session_close", session_close),
        ("as_of", as_of),
    ):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware")
    utc_open = session_open.astimezone(UTC)
    utc_close = session_close.astimezone(UTC)
    utc_as_of = as_of.astimezone(UTC)
    if utc_open >= utc_close:
        raise ValueError("session_open must be earlier than session_close")
    if utc_close > utc_as_of:
        raise ValueError("session is not complete at the requested as_of time")
    if expected_source_interval <= timedelta(0):
        raise ValueError("expected_source_interval must be positive")
    if not target_timeframe.strip():
        raise ValueError("target_timeframe must be non-empty")

    first = candles[0]
    if not first.is_timezone_aware:
        raise ValueError("source candle timestamps must be timezone-aware")
    symbol, source_timeframe = first.symbol, first.timeframe
    if not symbol.strip() or not source_timeframe.strip():
        raise ValueError("source symbol and timeframe must be non-empty")

    expected_open = utc_open
    highs: list[float] = []
    lows: list[float] = []
    volumes: list[float] = []
    for candle in candles:
        if not candle.is_timezone_aware:
            raise ValueError("source candle timestamps must be timezone-aware")
        if candle.symbol != symbol or candle.timeframe != source_timeframe:
            raise ValueError("all source candles must share symbol and timeframe")
        candle_open_utc = candle.opened_at.astimezone(UTC)
        candle_close_utc = candle.closed_at.astimezone(UTC)
        if candle_open_utc != expected_open:
            raise ValueError("source candles must cover the session contiguously")
        if candle_close_utc - candle_open_utc != expected_source_interval:
            raise ValueError("source candle duration does not match expected interval")
        if candle_close_utc > utc_close:
            raise ValueError("source candle extends beyond the session boundary")
        values = (candle.open, candle.high, candle.low, candle.close, candle.volume)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("source OHLCV values must be finite")
        if candle.volume < 0:
            raise ValueError("source volume must be non-negative")
        if candle.high < max(candle.open, candle.close, candle.low):
            raise ValueError("source high is inconsistent with OHLC")
        if candle.low > min(candle.open, candle.close, candle.high):
            raise ValueError("source low is inconsistent with OHLC")
        highs.append(candle.high)
        lows.append(candle.low)
        volumes.append(candle.volume)
        expected_open = candle_close_utc

    if expected_open != utc_close:
        raise ValueError("source candles do not cover the complete session")

    return Candle(
        symbol=symbol,
        timeframe=target_timeframe,
        opened_at=session_open,
        closed_at=session_close,
        open=first.open,
        high=max(highs),
        low=min(lows),
        close=candles[-1].close,
        volume=sum(volumes),
    )
