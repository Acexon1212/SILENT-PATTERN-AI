from dataclasses import replace

import pytest

from silent_pattern_ai.backtesting import CostModel
from silent_pattern_ai.risk import RiskPolicy, RiskState, RiskStatus, TradeSide, evaluate_risk


def state(**changes):
    return replace(RiskState("2026-12-15-WAT", 10_000, 10_000, 0), **changes)

def assess(**kwargs):
    values = {"policy": RiskPolicy(), "state": state(), "session_id": "2026-12-15-WAT",
              "side": TradeSide.LONG, "entry_price": 100.0, "stop_price": 98.0}
    values.update(kwargs)
    return evaluate_risk(**values)

def test_sizes_from_one_percent_equity_risk_and_explicit_stop():
    result=assess()
    assert result.status is RiskStatus.APPROVED
    assert result.risk_budget == 100
    assert result.quantity == pytest.approx(50)
    assert result.estimated_risk <= result.risk_budget

def test_missing_stop_is_rejected_without_guessing():
    result=assess(stop_price=None)
    assert result.status is RiskStatus.REJECTED and result.quantity == 0
    assert any("stop prices are required" in reason for reason in result.reasons)

def test_invalid_stop_geometry_is_rejected():
    assert assess(stop_price=101).status is RiskStatus.REJECTED
    assert assess(side=TradeSide.SHORT, stop_price=99).status is RiskStatus.REJECTED

def test_daily_drawdown_lock_uses_explicit_session_equity():
    result=assess(state=state(current_equity=9_800))
    assert result.status is RiskStatus.REJECTED
    assert result.daily_drawdown == pytest.approx(0.02)

def test_session_mismatch_rejects():
    assert assess(session_id="wrong").status is RiskStatus.REJECTED

def test_consecutive_loss_lock_rejects():
    assert assess(state=state(consecutive_losses=3)).status is RiskStatus.REJECTED

def test_exposure_cap_limits_quantity():
    result=assess(state=state(current_exposure=9_950))
    assert result.status is RiskStatus.APPROVED
    assert result.estimated_exposure <= 10_000
    assert result.quantity <= 0.5

def test_costs_reduce_size():
    plain=assess()
    costs=assess(cost_model=CostModel(fee_rate=.001, slippage_rate=.001, spread_rate=.002))
    assert costs.quantity < plain.quantity

def test_invalid_policy_is_rejected():
    with pytest.raises(ValueError): RiskPolicy(risk_per_trade=0)
    with pytest.raises(ValueError): RiskPolicy(max_daily_drawdown=1.1)
