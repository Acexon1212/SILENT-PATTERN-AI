from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.backtesting import (
    BacktestManifest,
    CostModel,
    Decision,
    FillSide,
    StrategySignal,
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


def test_next_bar_open_is_used_for_fill_reference() -> None:
    assert next_bar_open(bars(), 0) == 106


def test_next_bar_fill_requires_following_bar() -> None:
    with pytest.raises(IndexError):
        next_bar_open(bars(), 1)


def test_next_bar_rejects_mixed_series() -> None:
    first, second = bars()
    mixed = Candle(
        "ETHUSDT", "1h", second.opened_at, second.closed_at,
        second.open, second.high, second.low, second.close
    )
    with pytest.raises(ValueError, match="same series"):
        next_bar_open((first, mixed), 0)


def test_cost_model_round_trip_and_side_specific_fills() -> None:
    model = CostModel(fee_rate=0.001, slippage_rate=0.0005, spread_rate=0.001)
    assert model.round_trip_fraction() == pytest.approx(0.004)
    assert model.modeled_fill_price(100, FillSide.BUY) == pytest.approx(100.1)
    assert model.modeled_fill_price(100, FillSide.SELL) == pytest.approx(99.9)
    assert model.fee_for(1_000) == pytest.approx(1)


def test_cost_model_rejects_non_finite_or_negative_costs() -> None:
    with pytest.raises(ValueError):
        CostModel(fee_rate=float("nan"))
    with pytest.raises(ValueError):
        CostModel(slippage_rate=-0.01)


def test_strategy_signal_requires_closed_source_candle() -> None:
    closed = datetime(2026, 1, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="before it closed"):
        StrategySignal(
            "sig-1", "example", "1", "BTCUSDT", "1h",
            closed - timedelta(seconds=1), closed, 1.0
        )


def test_strategy_signal_rejects_naive_timestamps_and_non_finite_target() -> None:
    closed = datetime(2026, 1, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="timezone-aware"):
        StrategySignal("sig", "s", "1", "BTCUSDT", "1h", closed.replace(tzinfo=None), closed, 1)
    with pytest.raises(ValueError, match="finite"):
        StrategySignal("sig", "s", "1", "BTCUSDT", "1h", closed, closed, float("inf"))


def test_backtest_manifest_requires_reproducible_dataset_and_time_range() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    manifest = BacktestManifest(
        "exp-1", "strategy", "1", "dataset-1", "a" * 64, "BiQuote",
        "EURUSD", "1h", start, start + timedelta(days=1), start + timedelta(days=2),
        "abc123", "next-open-v1", 10_000, "USD", "UTC", 7,
    )
    assert manifest.initial_cash == 10_000
    with pytest.raises(ValueError, match="SHA-256"):
        BacktestManifest(
            "exp-1", "strategy", "1", "dataset-1", "not-a-hash", "BiQuote",
            "EURUSD", "1h", start, start + timedelta(days=1), start + timedelta(days=2),
            "abc123", "next-open-v1", 10_000, "USD", "UTC",
        )
