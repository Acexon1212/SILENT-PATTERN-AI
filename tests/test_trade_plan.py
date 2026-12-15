from dataclasses import replace
from datetime import datetime, timedelta, UTC

from silent_pattern_ai import multi_timeframe as mtf
from silent_pattern_ai.models import Candle
from silent_pattern_ai.multi_timeframe import DEFAULT_TIMEFRAMES
from silent_pattern_ai.trade_plan import PriceEvidence, generate_trade_plan


DURATIONS = {"1d": 86400, "4h": 14400, "1h": 3600, "15m": 900, "5m": 300}


def series(timeframe, as_of, bearish=False):
    highs = [20, 18, 15, 17, 19, 16, 15] if bearish else [10, 12, 15, 13, 14, 12, 18]
    lows = [15, 13, 10, 12, 14, 8, 8] if bearish else [5, 7, 9, 8, 9, 7, 9]
    opens = [17, 16, 12, 14, 16, 12, 10] if bearish else [7, 9, 10, 10, 11, 9, 10]
    closes = [18, 14, 11, 16, 17, 9, 9] if bearish else [8, 10, 14, 11, 12, 10, 16]
    duration = DURATIONS[timeframe]
    return [
        Candle("BTCUSDT", timeframe,
               as_of - timedelta(seconds=duration * (7-i)),
               as_of - timedelta(seconds=duration * (6-i)),
               opens[i], highs[i], lows[i], closes[i])
        for i in range(7)
    ]


def aligned_analysis(as_of, bearish=False):
    candles = {tf: series(tf, as_of, bearish) for tf in DEFAULT_TIMEFRAMES}
    return mtf.analyze_multi_timeframe(candles, as_of=as_of)


def level(price, source, at, confirmed=True):
    return PriceEvidence(price, source, at, "BTCUSDT", "5m", confirmed)


def test_generates_long_plan_from_aligned_confirmed_external_levels():
    now = datetime(2026, 2, 1, tzinfo=UTC)
    result = generate_trade_plan(
        aligned_analysis(now),
        entry=level(100, "confirmed-retest", now),
        stop_loss=level(95, "confirmed-swing-low", now),
        target_levels=(level(105, "pivot-r1", now), level(110, "pivot-r2", now)),
        as_of=now,
    )
    assert result.status == "QUALIFIED"
    assert result.direction == "LONG"
    assert result.plan is not None
    assert (result.plan.entry, result.plan.stop_loss, result.plan.tp1, result.plan.tp2) == (100, 95, 105, 110)
    assert result.plan.reward_risk_tp1 == 1
    assert result.plan.reward_risk_tp2 == 2


def test_generates_short_plan_from_aligned_bearish_evidence():
    now = datetime(2026, 2, 1, tzinfo=UTC)
    result = generate_trade_plan(
        aligned_analysis(now, bearish=True),
        entry=level(100, "confirmed-retest", now),
        stop_loss=level(105, "confirmed-swing-high", now),
        target_levels=(level(95, "support-1", now), level(90, "support-2", now)),
        as_of=now,
    )
    assert result.status == "QUALIFIED"
    assert result.direction == "SHORT"
    assert result.plan is not None
    assert (result.plan.tp1, result.plan.tp2) == (95, 90)


def test_waits_on_mixed_or_incomplete_mtf_even_with_valid_prices():
    now = datetime(2026, 2, 1, tzinfo=UTC)
    analysis = aligned_analysis(now)
    mixed = replace(analysis, status="WAIT", overall_bias="MIXED")
    result = generate_trade_plan(
        mixed, entry=level(100, "entry", now), stop_loss=level(95, "stop", now),
        target_levels=(level(105, "t1", now), level(110, "t2", now)), as_of=now,
    )
    assert result.status == "WAIT"
    assert result.plan is None


def test_waits_when_targets_do_not_meet_minimum_reward_risk():
    now = datetime(2026, 2, 1, tzinfo=UTC)
    result = generate_trade_plan(
        aligned_analysis(now), entry=level(100, "entry", now),
        stop_loss=level(95, "stop", now),
        target_levels=(level(101, "near", now), level(102, "near2", now)),
        as_of=now, minimum_reward_risk=1.0,
    )
    assert result.status == "WAIT"
    assert result.plan is None


def test_waits_on_unconfirmed_or_future_price_evidence():
    now = datetime(2026, 2, 1, tzinfo=UTC)
    result = generate_trade_plan(
        aligned_analysis(now), entry=level(100, "entry", now, False),
        stop_loss=level(95, "stop", now),
        target_levels=(level(105, "t1", now), level(110, "t2", now + timedelta(minutes=1))),
        as_of=now,
    )
    assert result.status == "WAIT"
    assert any("not confirmed" in reason for reason in result.reasons)
    assert any("after the requested cutoff" in reason for reason in result.reasons)


def test_missing_levels_and_invalid_cutoff_never_create_prices():
    now = datetime(2026, 2, 1, tzinfo=UTC)
    result = generate_trade_plan(
        aligned_analysis(now), entry=None, stop_loss=None, target_levels=(), as_of=now,
    )
    assert result.status == "WAIT"
    assert result.plan is None
    assert any("Missing entry" in reason for reason in result.reasons)


def test_waits_when_price_evidence_belongs_to_another_symbol():
    now = datetime(2026, 2, 1, tzinfo=UTC)
    result = generate_trade_plan(
        aligned_analysis(now),
        entry=PriceEvidence(100, "entry", now, "ETHUSDT", "5m"),
        stop_loss=level(95, "stop", now),
        target_levels=(level(105, "t1", now), level(110, "t2", now)),
        as_of=now,
    )
    assert result.status == "WAIT"
    assert result.plan is None
    assert any("symbol does not match" in reason for reason in result.reasons)
