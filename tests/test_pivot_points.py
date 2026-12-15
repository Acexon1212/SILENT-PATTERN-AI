from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.models import Candle
from silent_pattern_ai.pivot_points import (
    PivotMethod,
    build_trade_plan,
    calculate_pivot_levels,
)


def source_candle(
    *,
    opened: datetime | None = None,
    closed: datetime | None = None,
    open_price: float = 100,
    high: float = 110,
    low: float = 90,
    close: float = 100,
) -> Candle:
    opened = opened or datetime(2026, 1, 1, tzinfo=UTC)
    closed = closed or opened + timedelta(days=1)
    return Candle(
        "BTCUSDT", "1d", opened, closed,
        open_price, high, low, close, 10.0
    )


def test_classic_pivots_match_hand_calculated_fixture() -> None:
    levels = calculate_pivot_levels(
        source_candle(), as_of=datetime(2026, 1, 2, tzinfo=UTC)
    )
    assert levels.pp == pytest.approx(100)
    assert levels.r1 == pytest.approx(110)
    assert levels.r2 == pytest.approx(120)
    assert levels.r3 == pytest.approx(130)
    assert levels.s1 == pytest.approx(90)
    assert levels.s2 == pytest.approx(80)
    assert levels.s3 == pytest.approx(70)


def test_classic_level_ordering() -> None:
    levels = calculate_pivot_levels(
        source_candle(), as_of=datetime(2026, 1, 2, tzinfo=UTC)
    )
    assert levels.s3 < levels.s2 < levels.s1 < levels.pp < levels.r1 < levels.r2 < levels.r3


@pytest.mark.parametrize(
    ("method", "expected_pp"),
    [
        (PivotMethod.CLASSIC, 100),
        (PivotMethod.FIBONACCI, 100),
        (PivotMethod.CAMARILLA, 100),
        (PivotMethod.WOODIE, 100),
        (PivotMethod.DEMARK, 100),
    ],
)
def test_pivot_methods_return_expected_central_pivot(
    method: PivotMethod, expected_pp: float
) -> None:
    levels = calculate_pivot_levels(
        source_candle(), as_of=datetime(2026, 1, 2, tzinfo=UTC), method=method
    )
    assert levels.pp == pytest.approx(expected_pp)
    assert levels.method == method


def test_woodie_has_three_support_and_resistance_levels() -> None:
    levels = calculate_pivot_levels(
        source_candle(), as_of=datetime(2026, 1, 2, tzinfo=UTC),
        method=PivotMethod.WOODIE,
    )
    assert levels.r3 == pytest.approx(130)
    assert levels.s3 == pytest.approx(70)
    assert levels.r4 is None
    assert levels.s4 is None


def test_demark_has_only_first_support_and_resistance() -> None:
    levels = calculate_pivot_levels(
        source_candle(), as_of=datetime(2026, 1, 2, tzinfo=UTC),
        method=PivotMethod.DEMARK,
    )
    assert levels.r2 is None
    assert levels.s2 is None
    assert levels.r3 is None
    assert levels.s3 is None


def test_rejects_source_candle_not_closed_at_as_of() -> None:
    candle = source_candle()
    with pytest.raises(ValueError, match="not closed"):
        calculate_pivot_levels(candle, as_of=datetime(2026, 1, 1, 12, tzinfo=UTC))


def test_rejects_naive_as_of() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        calculate_pivot_levels(source_candle(), as_of=datetime(2026, 1, 2))


def test_rejects_invalid_ohlc_range() -> None:
    candle = source_candle(high=99)
    with pytest.raises(ValueError, match="high"):
        calculate_pivot_levels(candle, as_of=datetime(2026, 1, 2, tzinfo=UTC))


def test_rejects_non_finite_ohlc() -> None:
    candle = source_candle(close=float("nan"))
    with pytest.raises(ValueError, match="finite"):
        calculate_pivot_levels(candle, as_of=datetime(2026, 1, 2, tzinfo=UTC))


def test_long_trade_plan_selects_nearest_two_valid_targets() -> None:
    plan = build_trade_plan(
        direction="LONG", entry=100, stop_loss=95,
        target_levels=(102, 105, 110, 120), minimum_reward_risk=1.0,
    )
    assert plan is not None
    assert (plan.tp1, plan.tp2) == (105, 110)
    assert plan.risk_per_unit == 5
    assert plan.reward_risk_tp1 == pytest.approx(1)
    assert plan.reward_risk_tp2 == pytest.approx(2)


def test_short_trade_plan_selects_nearest_two_valid_targets() -> None:
    plan = build_trade_plan(
        direction="SHORT", entry=100, stop_loss=105,
        target_levels=(98, 95, 90, 80), minimum_reward_risk=1.0,
    )
    assert plan is not None
    assert (plan.tp1, plan.tp2) == (95, 90)


def test_trade_plan_returns_none_when_geometry_is_invalid() -> None:
    assert build_trade_plan(
        direction="LONG", entry=100, stop_loss=101,
        target_levels=(110, 120),
    ) is None
    assert build_trade_plan(
        direction="LONG", entry=100, stop_loss=95,
        target_levels=(101, 102),
    ) is None


def test_trade_plan_rejects_invalid_direction_and_non_finite_values() -> None:
    with pytest.raises(ValueError, match="direction"):
        build_trade_plan(
            direction="BUY", entry=100, stop_loss=95, target_levels=(110, 120)
        )
    with pytest.raises(ValueError, match="finite"):
        build_trade_plan(
            direction="LONG", entry=100, stop_loss=95,
            target_levels=(float("inf"), 120),
        )


def test_fibonacci_levels_match_documented_ratios() -> None:
    levels = calculate_pivot_levels(
        source_candle(), as_of=datetime(2026, 1, 2, tzinfo=UTC),
        method=PivotMethod.FIBONACCI,
    )
    assert levels.r1 == pytest.approx(107.64)
    assert levels.r2 == pytest.approx(112.36)
    assert levels.r3 == pytest.approx(120)
    assert levels.s1 == pytest.approx(92.36)
    assert levels.s2 == pytest.approx(87.64)
    assert levels.s3 == pytest.approx(80)


def test_camarilla_levels_match_quantalib_documented_constants() -> None:
    levels = calculate_pivot_levels(
        source_candle(), as_of=datetime(2026, 1, 2, tzinfo=UTC),
        method=PivotMethod.CAMARILLA,
    )
    assert levels.r1 == pytest.approx(100 + 20 * (1.0833 / 12))
    assert levels.r2 == pytest.approx(100 + 20 * (1.1666 / 12))
    assert levels.r3 == pytest.approx(100 + 20 * (1.25 / 12))
    assert levels.r4 == pytest.approx(100 + 20 * (1.5 / 12))
    assert levels.s4 == pytest.approx(100 - 20 * (1.5 / 12))


def test_demark_bullish_and_bearish_open_close_branches() -> None:
    as_of = datetime(2026, 1, 2, tzinfo=UTC)
    bullish = calculate_pivot_levels(
        source_candle(open_price=95, close=105), as_of=as_of,
        method=PivotMethod.DEMARK,
    )
    bearish = calculate_pivot_levels(
        source_candle(open_price=105, close=95), as_of=as_of,
        method=PivotMethod.DEMARK,
    )
    assert bullish.pp == pytest.approx(103.75)
    assert bullish.r1 == pytest.approx(117.5)
    assert bullish.s1 == pytest.approx(97.5)
    assert bearish.pp == pytest.approx(96.25)
    assert bearish.r1 == pytest.approx(102.5)
    assert bearish.s1 == pytest.approx(82.5)


def test_non_symmetric_classic_and_woodie_fixtures() -> None:
    candle = source_candle(open_price=90, high=120, low=80, close=110)
    as_of = datetime(2026, 1, 2, tzinfo=UTC)
    classic = calculate_pivot_levels(candle, as_of=as_of, method=PivotMethod.CLASSIC)
    assert classic.pp == pytest.approx(310 / 3)
    assert classic.r1 == pytest.approx(380 / 3)
    assert classic.s1 == pytest.approx(260 / 3)
    assert classic.r2 == pytest.approx(430 / 3)
    assert classic.s2 == pytest.approx(190 / 3)
    assert classic.r3 == pytest.approx(500 / 3)
    assert classic.s3 == pytest.approx(140 / 3)

    woodie = calculate_pivot_levels(candle, as_of=as_of, method=PivotMethod.WOODIE)
    assert woodie.pp == pytest.approx(105)
    assert woodie.r1 == pytest.approx(130)
    assert woodie.s1 == pytest.approx(90)
    assert woodie.r2 == pytest.approx(145)
    assert woodie.s2 == pytest.approx(65)
    assert woodie.r3 == pytest.approx(170)
    assert woodie.s3 == pytest.approx(50)


def test_non_symmetric_fibonacci_and_camarilla_fixtures() -> None:
    candle = source_candle(open_price=90, high=120, low=80, close=110)
    as_of = datetime(2026, 1, 2, tzinfo=UTC)
    fib = calculate_pivot_levels(candle, as_of=as_of, method=PivotMethod.FIBONACCI)
    pp = 310 / 3
    span = 40
    assert fib.pp == pytest.approx(pp)
    assert fib.r1 == pytest.approx(pp + 0.382 * span)
    assert fib.r2 == pytest.approx(pp + 0.618 * span)
    assert fib.r3 == pytest.approx(pp + span)
    assert fib.s1 == pytest.approx(pp - 0.382 * span)
    assert fib.s2 == pytest.approx(pp - 0.618 * span)
    assert fib.s3 == pytest.approx(pp - span)

    cam = calculate_pivot_levels(candle, as_of=as_of, method=PivotMethod.CAMARILLA)
    assert cam.pp == pytest.approx(pp)
    assert cam.r1 == pytest.approx(110 + 40 * (1.0833 / 12))
    assert cam.r2 == pytest.approx(110 + 40 * (1.1666 / 12))
    assert cam.r3 == pytest.approx(110 + 40 * (1.25 / 12))
    assert cam.r4 == pytest.approx(110 + 40 * (1.5 / 12))
    assert cam.s1 == pytest.approx(110 - 40 * (1.0833 / 12))
    assert cam.s2 == pytest.approx(110 - 40 * (1.1666 / 12))
    assert cam.s3 == pytest.approx(110 - 40 * (1.25 / 12))
    assert cam.s4 == pytest.approx(110 - 40 * (1.5 / 12))


def test_demark_equal_open_close_branch() -> None:
    levels = calculate_pivot_levels(
        source_candle(open_price=110, high=120, low=80, close=110),
        as_of=datetime(2026, 1, 2, tzinfo=UTC),
        method=PivotMethod.DEMARK,
    )
    assert levels.pp == pytest.approx(105)
    assert levels.r1 == pytest.approx(130)
    assert levels.s1 == pytest.approx(90)
