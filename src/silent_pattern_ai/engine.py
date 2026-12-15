"""Minimal event-driven, long-only research simulator with optional risk gate.

This module neither fetches market data nor places broker orders.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from math import isfinite

from .backtesting import CostModel, FillSide, StrategySignal
from .models import Candle
from .risk import RiskPolicy, RiskState, RiskStatus, TradeSide, evaluate_risk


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
    session_id: str
    session_drawdown: float
    consecutive_losses: int


@dataclass(frozen=True, slots=True)
class BacktestResult:
    orders: tuple[SimulatedOrder, ...]
    snapshots: tuple[PortfolioSnapshot, ...]
    final_cash: float
    final_position_units: float
    final_equity: float
    total_fees: float
    rejected_orders: int
    max_session_drawdown: float
    closed_trades: int
    consecutive_losses: int


Strategy = Callable[[tuple[Candle, ...], Candle, float], StrategySignal | None]
SessionIdentifier = Callable[[datetime], str]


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
    risk_policy: RiskPolicy | None = None,
    session_id_for: SessionIdentifier | None = None,
) -> BacktestResult:
    """Run next-bar-open simulation; optional risk checks happen before every entry.

    When risk_policy is enabled, session_id_for is mandatory and every opening
    signal must carry an explicit stop_price. Session start equity is the equity
    at the first supplied candle close in that session. Session calendar/timezone
    are caller-owned. No leverage, shorts or broker execution are supported.
    """
    _validate_series(candles)
    if not isfinite(initial_cash) or initial_cash <= 0:
        raise ValueError("initial_cash must be finite and positive")
    if risk_policy is not None and session_id_for is None:
        raise ValueError("session_id_for is required when risk management is enabled")

    costs = cost_model or CostModel()
    cash = float(initial_cash)
    units = 0.0
    average_entry: float | None = None
    realized_pnl = 0.0
    cumulative_fees = 0.0
    seen_signal_ids: set[str] = set()
    orders: list[SimulatedOrder] = []
    snapshots: list[PortfolioSnapshot] = []
    pending: StrategySignal | None = None
    current_session: str | None = None
    session_start_equity = float(initial_cash)
    session_max_drawdown = 0.0
    max_session_drawdown = 0.0
    consecutive_losses = 0
    closed_trades = 0
    open_trade_entry_fees = 0.0
    open_trade_net_pnl = 0.0

    for index, candle in enumerate(candles):
        session_id = session_id_for(candle.opened_at) if session_id_for else "UNCONFIGURED"
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("session_id_for must return a non-empty session identifier")
        if session_id != current_session:
            current_session = session_id
            session_start_equity = cash + units * candle.open
            session_max_drawdown = 0.0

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
                if delta > 1e-12 and risk_policy is not None:
                    equity_at_open = cash + units * candle.open
                    exposure_at_open = units * candle.open
                    risk_state = RiskState(
                        session_id=current_session,
                        session_start_equity=session_start_equity,
                        current_equity=equity_at_open,
                        current_exposure=exposure_at_open,
                        consecutive_losses=consecutive_losses,
                    )
                    decision = evaluate_risk(
                        policy=risk_policy,
                        state=risk_state,
                        session_id=current_session,
                        side=TradeSide.LONG,
                        entry_price=candle.open,
                        stop_price=signal.stop_price,
                        cost_model=costs,
                    )
                    if decision.status is RiskStatus.REJECTED:
                        orders.append(SimulatedOrder(
                            signal.signal_id, signal.decided_at, candle.opened_at,
                            FillSide.BUY, delta, candle.open, None, 0.0,
                            OrderStatus.REJECTED, "risk gate: " + "; ".join(decision.reasons),
                        ))
                        delta = 0.0
                    else:
                        target = units + min(delta, decision.quantity)
                        delta = target - units
                if abs(delta) <= 1e-12:
                    pass
                else:
                    side = FillSide.BUY if delta > 0 else FillSide.SELL
                    quantity = abs(delta)
                    fill_price = costs.modeled_fill_price(candle.open, side)
                    notional = quantity * fill_price
                    fee = costs.fee_for(notional)
                    if side is FillSide.BUY and notional + fee > cash + 1e-9:
                        orders.append(SimulatedOrder(
                            signal.signal_id, signal.decided_at, candle.opened_at,
                            side, quantity, candle.open, None, 0.0,
                            OrderStatus.REJECTED, "insufficient cash for notional plus fee",
                        ))
                    else:
                        if side is FillSide.BUY:
                            was_flat = units <= 1e-12
                            new_units = units + quantity
                            old_cost = (average_entry or 0.0) * units
                            average_entry = (old_cost + notional) / new_units
                            cash -= notional + fee
                            units = new_units
                            if was_flat:
                                open_trade_entry_fees = fee
                                open_trade_net_pnl = 0.0
                            else:
                                open_trade_entry_fees += fee
                        else:
                            if quantity > units + 1e-9:
                                orders.append(SimulatedOrder(
                                    signal.signal_id, signal.decided_at, candle.opened_at,
                                    side, quantity, candle.open, None, 0.0,
                                    OrderStatus.REJECTED, "sell quantity exceeds held position",
                                ))
                                continue
                            quantity = min(quantity, units)
                            gross = (fill_price - (average_entry or fill_price)) * quantity
                            allocated_entry_fee = open_trade_entry_fees * (quantity / units)
                            open_trade_entry_fees -= allocated_entry_fee
                            trade_piece_net = gross - allocated_entry_fee - fee
                            open_trade_net_pnl += trade_piece_net
                            realized_pnl += gross
                            cash += notional - fee
                            units -= quantity
                            if units <= 1e-12:
                                units = 0.0
                                average_entry = None
                                closed_trades += 1
                                consecutive_losses = consecutive_losses + 1 if open_trade_net_pnl < 0 else 0
                                open_trade_entry_fees = 0.0
                                open_trade_net_pnl = 0.0
                        cumulative_fees += fee
                        orders.append(SimulatedOrder(
                            signal.signal_id, signal.decided_at, candle.opened_at,
                            side, quantity, candle.open, fill_price, fee,
                            OrderStatus.FILLED,
                        ))

        market_value = units * candle.close
        unrealized = 0.0 if average_entry is None else (candle.close - average_entry) * units
        equity = cash + market_value
        drawdown = max(0.0, (session_start_equity - equity) / session_start_equity)
        session_max_drawdown = max(session_max_drawdown, drawdown)
        max_session_drawdown = max(max_session_drawdown, session_max_drawdown)
        snapshots.append(PortfolioSnapshot(
            candle.closed_at, cash, units, average_entry, candle.close,
            market_value, equity, realized_pnl, unrealized, cumulative_fees,
            session_id, drawdown, consecutive_losses,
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
        max_session_drawdown, closed_trades, consecutive_losses,
    )
