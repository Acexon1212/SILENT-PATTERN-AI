"""Pre-trade risk checks for research simulations; never routes broker orders."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from math import floor, isfinite

from .backtesting import CostModel


class TradeSide(StrEnum):
    LONG = "LONG"
    SHORT = "SHORT"

class RiskStatus(StrEnum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"

@dataclass(frozen=True, slots=True)
class RiskPolicy:
    risk_per_trade: float = 0.01
    max_daily_drawdown: float = 0.02
    max_portfolio_exposure: float = 1.0
    max_consecutive_losses: int = 3
    quantity_step: float = 0.00000001
    def __post_init__(self):
        for name in ("risk_per_trade", "max_daily_drawdown", "max_portfolio_exposure"):
            value = getattr(self, name)
            if not isfinite(value) or not 0 < value <= 1:
                raise ValueError(f"{name} must be finite and in (0, 1]")
        if self.max_consecutive_losses < 1:
            raise ValueError("max_consecutive_losses must be at least 1")
        if not isfinite(self.quantity_step) or self.quantity_step <= 0:
            raise ValueError("quantity_step must be finite and positive")

@dataclass(frozen=True, slots=True)
class RiskState:
    session_id: str
    session_start_equity: float
    current_equity: float
    current_exposure: float
    consecutive_losses: int = 0
    def __post_init__(self):
        if not self.session_id.strip():
            raise ValueError("session_id must identify the caller's trading session")
        for name in ("session_start_equity", "current_equity"):
            value = getattr(self, name)
            if not isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        if not isfinite(self.current_exposure) or self.current_exposure < 0:
            raise ValueError("current_exposure must be finite and non-negative")
        if self.consecutive_losses < 0:
            raise ValueError("consecutive_losses must be non-negative")

@dataclass(frozen=True, slots=True)
class RiskDecision:
    status: RiskStatus
    quantity: float
    risk_budget: float
    estimated_risk: float
    estimated_exposure: float
    daily_drawdown: float
    reasons: tuple[str, ...]

def evaluate_risk(*, policy: RiskPolicy, state: RiskState, session_id: str,
                  side: TradeSide, entry_price: float | None, stop_price: float | None,
                  cost_model: CostModel | None = None) -> RiskDecision:
    """Size from explicit stop evidence; caller owns session boundaries and accounting."""
    reasons = []
    if not session_id.strip() or session_id != state.session_id:
        reasons.append("session identifier does not match the supplied risk state")
    if entry_price is None or stop_price is None:
        reasons.append("confirmed entry and stop prices are required; no stop is invented")
    elif (not isfinite(entry_price) or not isfinite(stop_price)
          or entry_price <= 0 or stop_price <= 0):
        reasons.append("entry and stop prices must be finite and positive")
    elif side is TradeSide.LONG and stop_price >= entry_price:
        reasons.append("long stop must be below entry")
    elif side is TradeSide.SHORT and stop_price <= entry_price:
        reasons.append("short stop must be above entry")
    drawdown = max(0.0, (state.session_start_equity-state.current_equity)/state.session_start_equity)
    if drawdown >= policy.max_daily_drawdown:
        reasons.append("maximum daily drawdown reached")
    if state.consecutive_losses >= policy.max_consecutive_losses:
        reasons.append("maximum consecutive losses reached")
    if state.current_exposure >= state.current_equity*policy.max_portfolio_exposure:
        reasons.append("maximum portfolio exposure reached")
    if reasons:
        return RiskDecision(RiskStatus.REJECTED, 0.0, 0.0, 0.0, state.current_exposure,
                            drawdown, tuple(reasons))
    assert entry_price is not None and stop_price is not None
    costs = cost_model or CostModel()
    risk_per_unit = abs(entry_price-stop_price) + entry_price*costs.round_trip_fraction()
    if not isfinite(risk_per_unit) or risk_per_unit <= 0:
        return RiskDecision(RiskStatus.REJECTED, 0.0, 0.0, 0.0, state.current_exposure,
                            drawdown, ("risk per unit is not positive and finite",))
    budget = state.current_equity*policy.risk_per_trade
    risk_qty = budget/risk_per_unit
    remaining = max(0.0, state.current_equity*policy.max_portfolio_exposure-state.current_exposure)
    raw_qty = min(risk_qty, remaining/entry_price)
    quantity = floor(raw_qty/policy.quantity_step)*policy.quantity_step
    if quantity <= 0:
        return RiskDecision(RiskStatus.REJECTED, 0.0, budget, 0.0, state.current_exposure,
                            drawdown, ("risk or exposure limits leave no tradable quantity",))
    return RiskDecision(RiskStatus.APPROVED, quantity, budget, quantity*risk_per_unit,
                        state.current_exposure+quantity*entry_price, drawdown, ())
