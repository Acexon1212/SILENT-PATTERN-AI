"""Detector contracts. Implementations must declare their data requirements."""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from .models import Candle, PatternEvidence


@dataclass(frozen=True, slots=True)
class EvaluationContext:
    """Immutable snapshot of candles available at a historical decision time."""

    symbol: str
    timeframe: str
    as_of: datetime
    candles: tuple[Candle, ...]

    def __post_init__(self) -> None:
        if self.as_of.tzinfo is None or self.as_of.utcoffset() is None:
            raise ValueError("as_of must be timezone-aware")
        if any(candle.closed_at > self.as_of for candle in self.candles):
            raise ValueError("evaluation context contains a candle not yet closed")
        if any(candle.symbol != self.symbol for candle in self.candles):
            raise ValueError("evaluation context contains a different symbol")
        if any(candle.timeframe != self.timeframe for candle in self.candles):
            raise ValueError("evaluation context contains a different timeframe")
        if any(
            self.candles[i].opened_at >= self.candles[i + 1].opened_at
            for i in range(len(self.candles) - 1)
        ):
            raise ValueError("evaluation candles must be strictly chronological")


class PatternDetector(Protocol):
    """Structural interface implemented by each independent pattern detector."""

    detector_id: str
    version: str

    def detect(self, context: EvaluationContext) -> Sequence[PatternEvidence]:
        """Return evidence using only the immutable context supplied."""
        ...


def build_context(
    candles: Sequence[Candle], *, symbol: str, timeframe: str, as_of: datetime
) -> EvaluationContext:
    """Create a context containing only matching candles closed by as_of."""
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    eligible = tuple(
        candle
        for candle in candles
        if candle.symbol == symbol
        and candle.timeframe == timeframe
        and candle.closed_at <= as_of
    )
    return EvaluationContext(symbol, timeframe, as_of, eligible)
