"""Minimal event-driven, long-only strategy simulator.

This module is a software execution model. It does not fetch market data or place orders.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from math import isfinite

from .backtesting import CostModel, FillSide, StrategySignal
from .models import Candle


class OrderStatus(StrEnum):
    FILLED = "FILLED"
    REJECTED = "REJECTED"


@dataclass(frozen=True, slots=True)
class SimulatedOrder:
    signal_id: str
    created_at: datetime
    executed_at: datetime
    side: FillSide
    quantity: float
    reference_price: float
    fill_price: float | None
    fee: float
    status: OrderStatus
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class PortfolioSnapshot:
    timestamp: datetime
    cash: float
    position_units: float
    average_entry_price: float | None
    market_price: float
    market_value: float
    equity: float
    realized_pnl: float
    unrealized_pnl: float
    cumulative_fees: float


@dataclass(frozen=True, slots=True)
class BacktestResult:
    orders: tuple[SimulatedOrder, ...]
    snapshots: tuple[PortfolioSnapshot, ...]
    final_cash: float
    final_position_units: float
    final_equity: float
    total_fees: float
    rejected_orders: int


Strategy = Callable[[tuple[Candle, ...], Candle, float], StrategySignal | None]


def _validate_series(candles: Sequence[Candle]) -> None:
    if not candles:
        raise ValueError("at least one candle is required")
    first = candles[0]
    previous_close: datetime | None = None
    for index, candle in enumerate(candles):
        if candle.symbol != first.symbol or candle.timeframe != first.timeframe:
            raise ValueError("all candles must belong to one symbol/timeframe series")
        if not candle.is_timezone_aware:
            raise ValueError(f"candle[{index}] timestamps must be timezone-aware")
        if candle.closed_at <= candle.opened_at:
            raise ValueError(f"candle[{index}] has an invalid time range")
        values = (candle.open, candle.high, candle.low, candle.close)
        if any(not isfinite(value) or value <= 0 for value in values):
            raise ValueError(f"candle[{index}] OHLC values must be finite and positive")
        if candle.high < max(candle.open, candle.close, candle.low):
            raise ValueError(f"candle[{index}] high is inconsistent")
        if candle.low > min(candle.open, candle.close, candle.high):
            raise ValueError(f"candle[{index}] low is inconsistent")
        for name, value in (("volume", candle.volume), ("tick_volume", candle.tick_volume)):
            if value is not None and (not isfinite(value) or value < 0):
                raise ValueError(f"candle[{index}] {name} must be finite and non-negative")
        if previous_close is not None and candle.opened_at < previous_close:
            raise ValueError(f"candle[{index}] overlaps or is out of chronological order")
        previous_close = candle.closed_at


def run_event_driven_backtest(
    candles: Sequence[Candle],
    strategy: Strategy,
    *,
    initial_cash: float,
    cost_model: CostModel | None = None,
) -> BacktestResult:
    """Run a deterministic next-bar-open, cash-backed, long-only simulation.

    Strategy is called only after each candle closes. Its signal is eligible on
    the next supplied candle only. Orders are all-or-none; no leverage or shorts.
    """
    _validate_series(candles)
    if not isfinite(initial_cash) or initial_cash <= 0:
        raise ValueError("initial_cash must be finite and positive")

    cost_model = cost_model or CostModel()
    cash = float(initial_cash)
    units = 0.0
    average_entry: float | None = None
    realized_pnl = 0.0
    cumulative_fees = 0.0
    seen_signal_ids: set[str] = set()
    orders: list[SimulatedOrder] = []
    snapshots: list[PortfolioSnapshot] = []
    pending: StrategySignal | None = None

    for index, candle in enumerate(candles):
        if pending is not None:
            signal = pending
            pending = None
            target = signal.target_position_units
            if target < 0:
                orders.append(SimulatedOrder(
                    signal.signal_id, signal.decided_at, candle.opened_at,
                    FillSide.SELL, abs(target - units), candle.open, None, 0.0,
                    OrderStatus.REJECTED, "short positions are disabled",
                ))
            else:
                delta = target - units
                if abs(delta) <= 1e-12:
                    pass
                else:
                    side = FillSide.BUY if delta > 0 else FillSide.SELL
                    quantity = abs(delta)
                    fill_price = cost_model.modeled_fill_price(candle.open, side)
                    notional = quantity * fill_price
                    fee = cost_model.fee_for(notional)
                    if side is FillSide.BUY and notional + fee > cash + 1e-9:
                        orders.append(SimulatedOrder(
                            signal.signal_id, signal.decided_at, candle.opened_at,
                            side, quantity, candle.open, None, 0.0,
                            OrderStatus.REJECTED, "insufficient cash for notional plus fee",
                        ))
                    else:
                        if side is FillSide.BUY:
                            new_units = units + quantity
                            old_cost = (average_entry or 0.0) * units
                            average_entry = (old_cost + notional) / new_units
                            cash -= notional + fee
                            units = new_units
                        else:
                            if quantity > units + 1e-9:
                                orders.append(SimulatedOrder(
                                    signal.signal_id, signal.decided_at, candle.opened_at,
                                    side, quantity, candle.open, None, 0.0,
                                    OrderStatus.REJECTED, "sell quantity exceeds held position",
                                ))
                                continue
                            quantity = min(quantity, units)
                            realized_pnl += (fill_price - (average_entry or fill_price)) * quantity
                            cash += notional - fee
                            units -= quantity
                            if units <= 1e-12:
                                units = 0.0
                                average_entry = None
                        cumulative_fees += fee
                        orders.append(SimulatedOrder(
                            signal.signal_id, signal.decided_at, candle.opened_at,
                            side, quantity, candle.open, fill_price, fee,
                            OrderStatus.FILLED,
                        ))

        market_value = units * candle.close
        unrealized = 0.0 if average_entry is None else (candle.close - average_entry) * units
        snapshots.append(PortfolioSnapshot(
            candle.closed_at, cash, units, average_entry, candle.close,
            market_value, cash + market_value, realized_pnl, unrealized,
            cumulative_fees,
        ))

        history = tuple(candles[: index + 1])
        signal = strategy(history, candle, units)
        if signal is not None:
            if signal.signal_id in seen_signal_ids:
                continue
            seen_signal_ids.add(signal.signal_id)
            if signal.symbol != candle.symbol or signal.timeframe != candle.timeframe:
                raise ValueError("strategy signal belongs to a different series")
            if signal.source_candle_closed_at != candle.closed_at:
                raise ValueError("strategy signal must reference the current closed candle")
            if signal.decided_at < candle.closed_at:
                raise ValueError("strategy decision cannot precede the candle close")
            if index + 1 < len(candles):
                if candles[index + 1].opened_at < signal.decided_at:
                    raise ValueError("next candle opens before the strategy decision")
                pending = signal

    return BacktestResult(
        tuple(orders), tuple(snapshots), cash, units,
        snapshots[-1].equity, cumulative_fees,
        sum(order.status is OrderStatus.REJECTED for order in orders),
    )
