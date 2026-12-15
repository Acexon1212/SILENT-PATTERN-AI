"""Utilities that prevent detectors from treating open candles as confirmed."""

from __future__ import annotations

from datetime import datetime

from .models import Candle


def is_closed(candle: Candle, as_of: datetime) -> bool:
    """True only when the candle has ended by an aware evaluation timestamp."""
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        return False
    if not candle.is_timezone_aware:
        return False
    return candle.closed_at <= as_of


def closed_candles(candles: list[Candle], as_of: datetime) -> list[Candle]:
    """Return only candles fully closed by as_of; rejects naive evaluation times."""
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    return [candle for candle in candles if is_closed(candle, as_of)]
