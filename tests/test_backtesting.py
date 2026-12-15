from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.backtesting import (
    CostModel,
    Decision,
    next_bar_open,
    validate_decision_timing,
)
from silent_pattern_ai.models import Candle


def bars() -> tuple[Candle, Candle]:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    first = Candle("BTCUSDT", "1h", start, start + timedelta(hours=1), 100, 110, 90, 105, 1)
    second = Candle(
        "BTCUSDT", "1h", start + timedelta(hours=1),
        start + timedelta(hours=2), 106, 112, 101, 108, 2
    )
    return first, second


def test_decision_cannot_use_future_close() -> None:
    future = datetime(2026, 1, 1, 2, tzinfo=UTC)
    decision = Decision(future - timedelta(minutes=1), future, "BUY")
    assert "uses a candle before it closed" in validate_decision_timing([decision])[0]


def test_next_bar_open_is_used_for_fill() -> None:
    assert next_bar_open(bars(), 0) == 106


def test_next_bar_fill_requires_following_bar() -> None:
    with pytest.raises(IndexError):
        next_bar_open(bars(), 1)


def test_cost_model_round_trip() -> None:
    model = CostModel(fee_rate=0.001, slippage_rate=0.0005, spread_rate=0.001)
    assert model.round_trip_fraction() == pytest.approx(0.004)
