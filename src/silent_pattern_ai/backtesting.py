"""Causal backtesting contracts and small primitives; no engine is implemented here."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from math import isfinite

from .models import Candle


class FillSide(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass(frozen=True, slots=True)
class Decision:
    """A decision timestamp and the last candle close available to that decision."""

    decided_at: datetime
    source_candle_closed_at: datetime
    action: str


@dataclass(frozen=True, slots=True)
class StrategySignal:
    """Strategy intent expressed as a desired signed position, not an order or fill."""

    signal_id: str
    strategy_id: str
    strategy_version: str
    symbol: str
    timeframe: str
    decided_at: datetime
    source_candle_closed_at: datetime
    target_position_units: float
    stop_price: float | None = None

    def __post_init__(self) -> None:
        for field_name in (
            "signal_id",
            "strategy_id",
            "strategy_version",
            "symbol",
            "timeframe",
        ):
            if not getattr(self, field_name).strip():
                raise ValueError(f"{field_name} must not be empty")
        for field_name in ("decided_at", "source_candle_closed_at"):
            value = getattr(self, field_name)
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(f"{field_name} must be timezone-aware")
        if self.source_candle_closed_at > self.decided_at:
            raise ValueError("signal cannot use a candle before it closed")
        if not isfinite(self.target_position_units):
            raise ValueError("target position units must be finite")
        if self.stop_price is not None and (not isfinite(self.stop_price) or self.stop_price <= 0):
            raise ValueError("stop_price must be finite and positive when supplied")


@dataclass(frozen=True, slots=True)
class CostModel:
    """Proportional costs; fee/slippage are per side, spread is the full quoted spread."""

    fee_rate: float = 0.0
    slippage_rate: float = 0.0
    spread_rate: float = 0.0

    def __post_init__(self) -> None:
        rates = (self.fee_rate, self.slippage_rate, self.spread_rate)
        if any(not isfinite(rate) or rate < 0 for rate in rates):
            raise ValueError("cost rates must be finite and non-negative")
        if self.spread_rate / 2 + self.slippage_rate >= 1:
            raise ValueError("spread and slippage assumptions would create a non-positive sell fill")

    def round_trip_fraction(self) -> float:
        return 2 * self.fee_rate + 2 * self.slippage_rate + self.spread_rate

    def modeled_fill_price(self, reference_price: float, side: FillSide) -> float:
        """Apply half-spread plus per-side slippage to a next-bar reference open."""
        if not isfinite(reference_price) or reference_price <= 0:
            raise ValueError("reference price must be finite and positive")
        adjustment = self.spread_rate / 2 + self.slippage_rate
        multiplier = 1 + adjustment if side is FillSide.BUY else 1 - adjustment
        return reference_price * multiplier

    def fee_for(self, notional: float) -> float:
        if not isfinite(notional) or notional < 0:
            raise ValueError("notional must be finite and non-negative")
        return notional * self.fee_rate


@dataclass(frozen=True, slots=True)
class BacktestManifest:
    """Immutable provenance required to reproduce a strategy experiment."""

    experiment_id: str
    strategy_id: str
    strategy_version: str
    dataset_id: str
    dataset_sha256: str
    provider: str
    symbol: str
    timeframe: str
    period_start: datetime
    period_end: datetime
    retrieved_at: datetime
    code_revision: str
    execution_model_version: str
    initial_cash: float
    currency: str
    timezone: str
    random_seed: int | None = None

    def __post_init__(self) -> None:
        for field_name in (
            "experiment_id",
            "strategy_id",
            "strategy_version",
            "dataset_id",
            "provider",
            "symbol",
            "timeframe",
            "code_revision",
            "execution_model_version",
            "currency",
            "timezone",
        ):
            if not getattr(self, field_name).strip():
                raise ValueError(f"{field_name} must not be empty")
        digest = self.dataset_sha256.lower()
        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            raise ValueError("dataset_sha256 must be a 64-character SHA-256 hex digest")
        for field_name in ("period_start", "period_end", "retrieved_at"):
            value = getattr(self, field_name)
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(f"{field_name} must be timezone-aware")
        if self.period_end <= self.period_start:
            raise ValueError("period_end must be after period_start")
        if not isfinite(self.initial_cash) or self.initial_cash <= 0:
            raise ValueError("initial_cash must be finite and positive")


def validate_decision_timing(decisions: Iterable[Decision]) -> list[str]:
    """Reject decisions that claim to use a candle before it had closed."""
    errors: list[str] = []
    previous: datetime | None = None
    for index, decision in enumerate(decisions):
        if (
            decision.decided_at.tzinfo is None
            or decision.decided_at.utcoffset() is None
            or decision.source_candle_closed_at.tzinfo is None
            or decision.source_candle_closed_at.utcoffset() is None
        ):
            errors.append(f"decision[{index}]: timestamps must be timezone-aware")
            continue
        if decision.source_candle_closed_at > decision.decided_at:
            errors.append(f"decision[{index}]: uses a candle before it closed")
        if previous is not None and decision.decided_at < previous:
            errors.append(f"decision[{index}]: decisions are not chronological")
        previous = decision.decided_at
    return errors


def next_bar_open(candles: tuple[Candle, ...], signal_index: int) -> float:
    """Return the next candle open; never fill a close-based signal on its own bar."""
    next_index = signal_index + 1
    if signal_index < 0 or next_index >= len(candles):
        raise IndexError("a following candle is required for next-bar execution")
    signal = candles[signal_index]
    following = candles[next_index]
    if following.symbol != signal.symbol or following.timeframe != signal.timeframe:
        raise ValueError("signal and execution candles must belong to the same series")
    if following.opened_at < signal.closed_at:
        raise ValueError("next candle opens before signal candle closes")
    if following.closed_at <= following.opened_at:
        raise ValueError("execution candle has an invalid time range")
    return following.open
