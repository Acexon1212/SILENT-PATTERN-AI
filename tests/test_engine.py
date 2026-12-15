from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.backtesting import CostModel, StrategySignal
from silent_pattern_ai.engine import OrderStatus, run_event_driven_backtest
from silent_pattern_ai.models import Candle
from silent_pattern_ai.risk import RiskPolicy


def make_bars(opens=(100, 101, 102, 103)):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    return tuple(
        Candle("BTCUSDT", "1h", start + timedelta(hours=i),
               start + timedelta(hours=i + 1), price, price + 2,
               price - 2, price + 1, volume=10)
        for i, price in enumerate(opens)
    )


def signal_for(candle, target, signal_id="s1"):
    return StrategySignal(signal_id, "test", "1", candle.symbol, candle.timeframe,
                          candle.closed_at, candle.closed_at, target)


def test_signal_executes_only_at_next_bar_open_and_tracks_equity():
    bars = make_bars()
    def strategy(history, candle, position):
        return signal_for(candle, 1.0) if len(history) == 1 else None
    result = run_event_driven_backtest(bars, strategy, initial_cash=1_000)
    assert len(result.orders) == 1
    order = result.orders[0]
    assert order.status is OrderStatus.FILLED
    assert order.executed_at == bars[1].opened_at
    assert order.reference_price == bars[1].open
    assert order.fill_price == bars[1].open
    assert result.final_position_units == 1.0
    assert len(result.snapshots) == len(bars)


def test_insufficient_cash_rejects_entire_order():
    bars = make_bars()
    def strategy(history, candle, position):
        return signal_for(candle, 100.0) if len(history) == 1 else None
    result = run_event_driven_backtest(bars, strategy, initial_cash=100)
    assert result.orders[0].status is OrderStatus.REJECTED
    assert result.final_cash == 100
    assert result.final_position_units == 0


def test_short_target_is_rejected():
    bars = make_bars()
    def strategy(history, candle, position):
        return signal_for(candle, -1.0) if len(history) == 1 else None
    result = run_event_driven_backtest(bars, strategy, initial_cash=1_000)
    assert result.orders[0].status is OrderStatus.REJECTED
    assert "short" in result.orders[0].reason


def test_flattening_position_updates_cash_and_realized_pnl():
    bars = make_bars((100, 110, 120, 130))
    def strategy(history, candle, position):
        if len(history) == 1:
            return signal_for(candle, 1.0, "buy")
        if len(history) == 2:
            return signal_for(candle, 0.0, "sell")
        return None
    result = run_event_driven_backtest(bars, strategy, initial_cash=1_000)
    assert [order.status for order in result.orders] == [OrderStatus.FILLED, OrderStatus.FILLED]
    assert result.final_position_units == 0
    assert result.final_cash == 1_010
    assert result.snapshots[-1].realized_pnl == 10


def test_fees_and_spread_are_applied_to_fill():
    bars = make_bars()
    def strategy(history, candle, position):
        return signal_for(candle, 1.0) if len(history) == 1 else None
    costs = CostModel(fee_rate=0.001, slippage_rate=0.001, spread_rate=0.002)
    result = run_event_driven_backtest(bars, strategy, initial_cash=1_000, cost_model=costs)
    order = result.orders[0]
    assert order.fill_price == pytest.approx(bars[1].open * 1.002)
    assert order.fee == pytest.approx(order.fill_price * 0.001)
    assert result.total_fees == pytest.approx(order.fee)


def test_duplicate_signal_ids_are_ignored():
    bars = make_bars()
    def strategy(history, candle, position):
        return signal_for(candle, 1.0, "same-id")
    result = run_event_driven_backtest(bars, strategy, initial_cash=1_000)
    assert len(result.orders) == 1


def test_future_or_stale_candle_signal_is_rejected():
    bars = make_bars()
    def strategy(history, candle, position):
        if len(history) == 1:
            return StrategySignal("bad", "test", "1", candle.symbol, candle.timeframe,
                                  candle.closed_at, candle.closed_at - timedelta(seconds=1), 1)
        return None
    with pytest.raises(ValueError, match="current closed candle"):
        run_event_driven_backtest(bars, strategy, initial_cash=1_000)


def test_invalid_candle_series_is_rejected():
    bars = make_bars()
    bad = Candle("ETHUSDT", "1h", bars[1].opened_at, bars[1].closed_at,
                 100, 99, 98, 100)
    with pytest.raises(ValueError, match="one symbol/timeframe"):
        run_event_driven_backtest((bars[0], bad), lambda *_: None, initial_cash=1000)



def test_risk_gate_caps_entry_size_and_requires_stop():
    bars = make_bars()
    def strategy(history, candle, position):
        return StrategySignal("risk-buy", "test", "1", candle.symbol, candle.timeframe,
                              candle.closed_at, candle.closed_at, 100.0, stop_price=99.0) if len(history) == 1 else None
    result = run_event_driven_backtest(
        bars, strategy, initial_cash=10_000, risk_policy=RiskPolicy(),
        session_id_for=lambda timestamp: timestamp.date().isoformat(),
    )
    order = result.orders[0]
    assert order.status is OrderStatus.FILLED
    assert order.quantity < 100.0
    assert order.quantity == pytest.approx(100.0)  # 1% risk / 1 price unit at the next open
    assert result.final_position_units == order.quantity


def test_risk_gate_rejects_entry_when_stop_is_missing():
    bars = make_bars()
    def strategy(history, candle, position):
        return signal_for(candle, 1.0) if len(history) == 1 else None
    result = run_event_driven_backtest(
        bars, strategy, initial_cash=1_000, risk_policy=RiskPolicy(),
        session_id_for=lambda timestamp: timestamp.date().isoformat(),
    )
    assert result.orders[0].status is OrderStatus.REJECTED
    assert "risk gate" in result.orders[0].reason
    assert result.final_position_units == 0


def test_risk_gate_requires_explicit_session_identifier_function():
    with pytest.raises(ValueError, match="session_id_for"):
        run_event_driven_backtest(make_bars(), lambda *_: None, initial_cash=1_000,
                                  risk_policy=RiskPolicy())


def test_session_drawdown_and_closed_trade_loss_streak_are_accounted():
    bars = make_bars((100, 90, 80, 70, 60, 50))
    def strategy(history, candle, position):
        if len(history) in (1, 3, 5):
            return StrategySignal(f"buy-{len(history)}", "test", "1", candle.symbol,
                                  candle.timeframe, candle.closed_at, candle.closed_at,
                                  1.0, stop_price=1.0) if candle.close > 1 else None
        if len(history) in (2, 4):
            return signal_for(candle, 0.0, f"sell-{len(history)}")
        return None
    result = run_event_driven_backtest(
        bars, strategy, initial_cash=1_000,
        session_id_for=lambda timestamp: timestamp.date().isoformat(),
    )
    assert result.closed_trades == 2
    assert result.consecutive_losses == 2
    assert result.max_session_drawdown > 0
    assert result.snapshots[-1].consecutive_losses == 2
