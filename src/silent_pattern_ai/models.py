"""Typed domain models shared by data and pattern engines."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class SignalStatus(StrEnum):
    CONFIRMED = "CONFIRMED"
    DEVELOPING = "DEVELOPING"
    INVALIDATED = "INVALIDATED"
    UNVERIFIED = "UNVERIFIED"


@dataclass(frozen=True, slots=True)
class Candle:
    """One OHLCV candle. Timestamps must be timezone-aware."""

    symbol: str
    timeframe: str
    opened_at: datetime
    closed_at: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None
    tick_volume: float | None = None
    volume_source: str | None = None

    @property
    def is_timezone_aware(self) -> bool:
        return (
            self.opened_at.tzinfo is not None
            and self.opened_at.utcoffset() is not None
            and self.closed_at.tzinfo is not None
            and self.closed_at.utcoffset() is not None
        )


@dataclass(frozen=True, slots=True)
class PriceLevels:
    """Optional trade-planning levels; absent values must remain absent."""

    entry: float | None = None
    tp1: float | None = None
    tp2: float | None = None
    stop_loss: float | None = None
    risk_reward_tp1: float | None = None
    risk_reward_tp2: float | None = None


@dataclass(frozen=True, slots=True)
class PatternEvidence:
    """A detector's evidence, not a claim of predictive certainty."""

    pattern_name: str
    detector_id: str
    detector_version: str
    symbol: str
    timeframe: str
    status: SignalStatus
    observed_at: datetime
    evidence: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    levels: PriceLevels = PriceLevels()
