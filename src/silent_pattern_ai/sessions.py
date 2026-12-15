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
    volumes: list[float | None] = []
    tick_volumes: list[float | None] = []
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
        values = (candle.open, candle.high, candle.low, candle.close)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("source OHLC values must be finite")
        for label, volume in (("volume", candle.volume), ("tick volume", candle.tick_volume)):
            if volume is not None and (not math.isfinite(volume) or volume < 0):
                raise ValueError(f"source {label} must be finite and non-negative when supplied")
        if candle.high < max(candle.open, candle.close, candle.low):
            raise ValueError("source high is inconsistent with OHLC")
        if candle.low > min(candle.open, candle.close, candle.high):
            raise ValueError("source low is inconsistent with OHLC")
        highs.append(candle.high)
        lows.append(candle.low)
        volumes.append(candle.volume)
        tick_volumes.append(candle.tick_volume)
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
        volume=sum(value for value in volumes if value is not None) if all(value is not None for value in volumes) else None,
        tick_volume=sum(value for value in tick_volumes if value is not None) if all(value is not None for value in tick_volumes) else None,
        volume_source=first.volume_source if all(c.volume_source == first.volume_source for c in candles) else None,
    )



def aggregate_completed_period(
    candles: Sequence[Candle],
    *,
    expected_sessions: Sequence[tuple[datetime, datetime]],
    period_open: datetime,
    period_close: datetime,
    as_of: datetime,
    target_timeframe: str,
) -> Candle:
    """Aggregate completed session candles into a larger completed period.

    Unlike intraday-bar aggregation, this accepts calendar gaps between
    expected sessions (for example, a weekend between Friday and Monday).
    The caller supplies the exact session windows from the instrument calendar.
    Every expected session must have exactly one matching completed candle.
    """
    if not candles or not expected_sessions:
        raise ValueError("candles and expected_sessions must be non-empty")
    boundaries = [("period_open", period_open), ("period_close", period_close), ("as_of", as_of)]
    for name, value in boundaries:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware")
    utc_period_open = period_open.astimezone(UTC)
    utc_period_close = period_close.astimezone(UTC)
    utc_as_of = as_of.astimezone(UTC)
    if utc_period_open >= utc_period_close:
        raise ValueError("period_open must be earlier than period_close")
    if utc_period_close > utc_as_of:
        raise ValueError("period is not complete at the requested as_of time")
    if not target_timeframe.strip():
        raise ValueError("target_timeframe must be non-empty")

    normalized_windows: list[tuple[datetime, datetime]] = []
    previous_close: datetime | None = None
    for session_open, session_close in expected_sessions:
        if (
            session_open.tzinfo is None or session_open.utcoffset() is None
            or session_close.tzinfo is None or session_close.utcoffset() is None
        ):
            raise ValueError("expected session boundaries must be timezone-aware")
        open_utc, close_utc = session_open.astimezone(UTC), session_close.astimezone(UTC)
        if open_utc >= close_utc:
            raise ValueError("each expected session must have positive duration")
        if open_utc < utc_period_open or close_utc > utc_period_close:
            raise ValueError("expected session falls outside the period")
        if previous_close is not None and open_utc < previous_close:
            raise ValueError("expected sessions must be ordered and non-overlapping")
        normalized_windows.append((open_utc, close_utc))
        previous_close = close_utc

    first = candles[0]
    if not first.is_timezone_aware:
        raise ValueError("source candle timestamps must be timezone-aware")
    symbol, source_timeframe = first.symbol, first.timeframe
    highs: list[float] = []
    lows: list[float] = []
    volumes: list[float | None] = []
    tick_volumes: list[float | None] = []
    if len(candles) != len(normalized_windows):
        raise ValueError("one completed candle is required for every expected session")

    for candle, (expected_open, expected_close) in zip(candles, normalized_windows, strict=True):
        if not candle.is_timezone_aware:
            raise ValueError("source candle timestamps must be timezone-aware")
        if candle.symbol != symbol or candle.timeframe != source_timeframe:
            raise ValueError("all source candles must share symbol and timeframe")
        if (
            candle.opened_at.astimezone(UTC) != expected_open
            or candle.closed_at.astimezone(UTC) != expected_close
        ):
            raise ValueError("source candle does not match its expected session window")
        values = (candle.open, candle.high, candle.low, candle.close)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("source OHLC values must be finite")
        for label, volume in (("volume", candle.volume), ("tick volume", candle.tick_volume)):
            if volume is not None and (not math.isfinite(volume) or volume < 0):
                raise ValueError(f"source {label} must be finite and non-negative when supplied")
        if candle.high < max(candle.open, candle.close, candle.low):
            raise ValueError("source high is inconsistent with OHLC")
        if candle.low > min(candle.open, candle.close, candle.high):
            raise ValueError("source low is inconsistent with OHLC")
        highs.append(candle.high)
        lows.append(candle.low)
        volumes.append(candle.volume)
        tick_volumes.append(candle.tick_volume)

    return Candle(
        symbol=symbol,
        timeframe=target_timeframe,
        opened_at=period_open,
        closed_at=period_close,
        open=first.open,
        high=max(highs),
        low=min(lows),
        close=candles[-1].close,
        volume=sum(value for value in volumes if value is not None) if all(value is not None for value in volumes) else None,
        tick_volume=sum(value for value in tick_volumes if value is not None) if all(value is not None for value in tick_volumes) else None,
        volume_source=first.volume_source if all(c.volume_source == first.volume_source for c in candles) else None,
    )
