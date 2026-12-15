"""Small causal backtest primitives; not a complete trading strategy engine."""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Iterable
from datetime import datetime

from .models import Candle


@dataclass(frozen=True, slots=True)
class Decision:
    """A decision timestamp and the last candle close available to that decision."""

    decided_at: datetime
    source_candle_closed_at: datetime
    action: str


@dataclass(frozen=True, slots=True)
class CostModel:
    """Simple proportional cost assumptions; rates are fractions, not percentages."""

    fee_rate: float = 0.0
    slippage_rate: float = 0.0
    spread_rate: float = 0.0

    def __post_init__(self) -> None:
        if any(rate < 0 for rate in (self.fee_rate, self.slippage_rate, self.spread_rate)):
            raise ValueError("cost rates must be non-negative")

    def round_trip_fraction(self) -> float:
        return 2 * self.fee_rate + 2 * self.slippage_rate + self.spread_rate


def validate_decision_timing(decisions: Iterable[Decision]) -> list[str]:
    """Reject decisions that claim to use a candle before it had closed."""
    errors: list[str] = []
    previous: datetime | None = None
    for index, decision in enumerate(decisions):
        if decision.decided_at.tzinfo is None or decision.source_candle_closed_at.tzinfo is None:
            errors.append(f"decision[{index}]: timestamps must be timezone-aware")
            continue
        if decision.source_candle_closed_at > decision.decided_at:
            errors.append(f"decision[{index}]: uses a candle before it closed")
        if previous is not None and decision.decided_at < previous:
            errors.append(f"decision[{index}]: decisions are not chronological")
        previous = decision.decided_at
    return errors


def next_bar_open(candles: tuple[Candle, ...], signal_index: int) -> float:
    """Return next candle open; prevents same-bar close look-ahead fills."""
    next_index = signal_index + 1
    if signal_index < 0 or next_index >= len(candles):
        raise IndexError("a following candle is required for next-bar execution")
    signal = candles[signal_index]
    following = candles[next_index]
    if following.opened_at < signal.closed_at:
        raise ValueError("next candle opens before signal candle closes")
    return following.open
