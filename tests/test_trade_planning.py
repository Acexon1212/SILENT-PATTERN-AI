from datetime import UTC, datetime, timedelta

from silent_pattern_ai.market_structure import (
    MarketStructureResult,
    SwingPoint,
    analyze_market_structure,
)
from silent_pattern_ai.models import Candle
from silent_pattern_ai.trade_planning import (
    STYLE_TIMEFRAMES,
    build_pivot_confluence_score,
    build_style_pivot_levels,
    build_style_trade_plan,
    calculate_market_context,
    calculate_pivot_families,
)


def candle(timeframe="1d"):
    end = datetime(2026, 12, 15, tzinfo=UTC)
    return Candle(
        symbol="EURUSD", timeframe=timeframe,
        opened_at=end - timedelta(days=1), closed_at=end,
        open=1.10, high=1.12, low=1.08, close=1.11,
    )


def test_trading_styles_use_required_timeframe_pairings():
    assert STYLE_TIMEFRAMES["CLASSIC_INTRADAY"] == {
        "bias": "1h", "structure": "15m", "entry": "5m", "pivot": "15m"
    }
    assert STYLE_TIMEFRAMES["FAST_SCALPING"] == {
        "bias": "15m", "structure": "5m", "entry": "1m", "pivot": "5m"
    }
    assert STYLE_TIMEFRAMES["SLOWER_INTRADAY"] == {
        "bias": "1d", "structure": "4h", "entry": "30m", "pivot": "4h"
    }


def test_pivot_families_include_all_five_requested_methods():
    levels = calculate_pivot_families(candle())
    assert {row["family"] for row in levels} == {
        "CLASSIC", "FIBONACCI", "CAMARILLA", "WOODIE", "DEMARK"
    }
    assert all(float(row["price"]) > 0 for row in levels)
    camarilla_pp = next(row["price"] for row in levels
                        if row["family"] == "CAMARILLA" and row["level"] == "P")
    assert camarilla_pp == round((1.12 + 1.08 + 1.11) / 3, 10)
    assert all(row["period"] == "DAILY" for row in levels)


def test_fast_scalping_builds_5m_operative_pivots_and_keeps_15m_daily_context():
    as_of = datetime(2026, 12, 16, 12, tzinfo=UTC)
    operative_5m = Candle(
        symbol="EURUSD", timeframe="5m",
        opened_at=as_of - timedelta(minutes=5), closed_at=as_of,
        open=1.10, high=1.105, low=1.095, close=1.102,
    )
    context_15m = Candle(
        symbol="EURUSD", timeframe="15m",
        opened_at=as_of - timedelta(minutes=15), closed_at=as_of,
        open=1.10, high=1.108, low=1.092, close=1.103,
    )
    daily = [
        Candle(
            symbol="EURUSD", timeframe="1d",
            opened_at=datetime(2026, 12, 7 + index, tzinfo=UTC),
            closed_at=datetime(2026, 12, 8 + index, tzinfo=UTC),
            open=1.10, high=1.12 + index * 0.001,
            low=1.08 - index * 0.001, close=1.11 + index * 0.0005,
        )
        for index in range(5)
    ]
    levels = build_style_pivot_levels(
        style="FAST_SCALPING",
        candles_by_timeframe={"5m": [operative_5m], "15m": [context_15m], "1d": daily},
        as_of=as_of,
    )
    periods = {row["period"] for row in levels}
    assert periods == {"INTRADAY_5M", "INTRADAY_15M", "DAILY", "WEEKLY"}
    assert {row["family"] for row in levels if row["period"] == "INTRADAY_5M"} == {
        "CLASSIC", "FIBONACCI", "CAMARILLA", "WOODIE", "DEMARK"
    }
    assert {row["family"] for row in levels if row["period"] == "INTRADAY_15M"} == {
        "CLASSIC", "FIBONACCI", "CAMARILLA", "WOODIE", "DEMARK"
    }


def test_daily_only_levels_do_not_masquerade_as_fast_pivots():
    as_of = datetime(2026, 12, 16, 12, tzinfo=UTC)
    daily = [candle("1d")]
    levels = build_style_pivot_levels(
        style="FAST_SCALPING", candles_by_timeframe={"1d": daily}, as_of=as_of
    )
    assert levels
    assert all(row["period"] != "INTRADAY_15M" for row in levels)


def test_pivot_score_is_auditable_and_not_a_probability():
    start = datetime(2026, 12, 16, tzinfo=UTC)
    candles = [
        Candle(
            symbol="EURUSD", timeframe="1m",
            opened_at=start + timedelta(minutes=index),
            closed_at=start + timedelta(minutes=index + 1),
            open=1.10, high=1.101, low=1.099, close=1.1005,
        )
        for index in range(16)
    ]
    levels = [
        {"period": "INTRADAY_15M", "family": family, "level": "S1", "price": 1.1002}
        for family in ("CLASSIC", "FIBONACCI", "CAMARILLA", "WOODIE")
    ] + [
        {"period": "DAILY", "family": "CLASSIC", "level": "P", "price": 1.1001},
        {"period": "WEEKLY", "family": "CLASSIC", "level": "P", "price": 1.1000},
    ]
    result = build_pivot_confluence_score(
        current_price=1.1005, entry_candles=candles, bias="BULLISH",
        pivot_levels=levels,
        patterns=[{"type": "ORDER_BLOCK", "direction": "BULLISH", "status": "CONFIRMED"}],
        structure_direction="BULLISH", pivot_timeframe="15m",
    )
    assert 0 <= result["score"] <= 100
    assert result["state"] in {"STRONG_CONFLUENCE", "BUILDING", "WEAK_CONFLUENCE"}
    assert set(result["components"]) == {
        "operative_pivot_proximity", "operative_family_agreement",
        "other_intraday_pivot_alignment", "daily_weekly_context",
        "confirmed_pattern_alignment", "market_structure_alignment",
    }
    assert "not probability" in result["methodology"]


def test_pivot_score_waits_without_a_directional_context():
    result = build_pivot_confluence_score(
        current_price=1.1, entry_candles=[], bias="UNKNOWN",
        pivot_levels=[], patterns=[], structure_direction="UNKNOWN",
        pivot_timeframe="15m",
    )
    assert result["state"] == "WAIT_CONTEXT"


def test_trade_plan_waits_when_style_timeframes_are_missing():
    result = build_style_trade_plan(
        style="CLASSIC_INTRADAY", candles_by_timeframe={},
        structures={}, patterns=[], pivot_levels=[],
    )
    assert result["status"] == "WAIT"
    assert "1h" in result["reason"]
    assert "15m" in result["reason"]
    assert "5m" in result["reason"]


def test_unknown_trading_style_is_rejected_as_wait():
    result = build_style_trade_plan(
        style="UNKNOWN", candles_by_timeframe={},
        structures={}, patterns=[], pivot_levels=[],
    )
    assert result["status"] == "WAIT"


def test_market_context_labels_volume_and_cvd_as_candle_proxies():
    start = datetime(2026, 12, 15, tzinfo=UTC)
    candles = []
    for index in range(40):
        price = 1.10 + index * 0.001
        opened = start + timedelta(minutes=index)
        candles.append(Candle(
            symbol="EURUSD", timeframe="1m",
            opened_at=opened, closed_at=opened + timedelta(minutes=1),
            open=price, high=price + 0.0015, low=price - 0.0005,
            close=price + 0.001, volume=100 + index,
            volume_source="PROVIDER_REPORTED",
        ))
    structure = analyze_market_structure(candles, as_of=candles[-1].closed_at)
    context = calculate_market_context(candles, structure)
    assert context["adx"] >= 0
    assert context["dmi_bias"] == "BULLISH"
    assert context["flow"]["status"] == "AVAILABLE"
    assert context["flow"]["poc"] > 0
    assert context["flow"]["cvd_is_true_orderflow"] is False
    assert context["flow"]["cvd_proxy"] > 0

def test_all_available_intraday_periods_contribute_to_the_pivot_map():
    as_of = datetime(2026, 12, 16, 12, tzinfo=UTC)
    candles_by_timeframe = {}
    for timeframe, minutes in (
        ("1m", 1), ("5m", 5), ("15m", 15),
        ("30m", 30), ("1h", 60), ("4h", 240),
    ):
        opened = as_of - timedelta(minutes=minutes)
        candles_by_timeframe[timeframe] = [
            Candle(
                symbol="EURUSD", timeframe=timeframe,
                opened_at=opened, closed_at=as_of,
                open=1.10, high=1.105, low=1.095, close=1.102,
            )
        ]
    levels = build_style_pivot_levels(
        style="FAST_SCALPING", candles_by_timeframe=candles_by_timeframe,
        as_of=as_of,
    )
    periods = {row["period"] for row in levels}
    assert periods == {
        "INTRADAY_1M", "INTRADAY_5M", "INTRADAY_15M",
        "INTRADAY_30M", "INTRADAY_1H", "INTRADAY_4H",
    }


def test_multi_timeframe_pivot_score_counts_supporting_periods_once():
    start = datetime(2026, 12, 16, tzinfo=UTC)
    candles = [
        Candle(
            symbol="EURUSD", timeframe="1m",
            opened_at=start + timedelta(minutes=index),
            closed_at=start + timedelta(minutes=index + 1),
            open=1.10, high=1.101, low=1.099, close=1.1005,
        )
        for index in range(16)
    ]
    levels = []
    for period, families in (
        ("INTRADAY_15M", ("CLASSIC", "FIBONACCI", "CAMARILLA", "WOODIE")),
        ("INTRADAY_5M", ("CLASSIC", "FIBONACCI", "WOODIE")),
        ("INTRADAY_1H", ("CLASSIC", "CAMARILLA")),
        ("DAILY", ("CLASSIC",)),
        ("WEEKLY", ("CLASSIC",)),
    ):
        for family in families:
            levels.append({
                "period": period, "family": family, "level": "S1",
                "price": 1.1002,
            })
    result = build_pivot_confluence_score(
        current_price=1.1005, entry_candles=candles, bias="BULLISH",
        pivot_levels=levels,
        patterns=[{"type": "ORDER_BLOCK", "direction": "BULLISH", "status": "CONFIRMED"}],
        structure_direction="BULLISH", pivot_timeframe="15m",
    )
    assert result["aligned_intraday_periods"] == ["INTRADAY_1H", "INTRADAY_5M"]
    assert result["aligned_macro_periods"] == ["DAILY", "WEEKLY"]
    assert result["components"]["other_intraday_pivot_alignment"] > 0
    assert result["components"]["daily_weekly_context"] > 0



def test_unvalidated_pattern_plan_is_never_promoted_to_conditional():
    as_of = datetime(2026, 12, 16, 12, tzinfo=UTC)
    frames = {
        "1h": 60, "15m": 15, "5m": 5,
    }
    candles_by_timeframe = {}
    for timeframe, minutes in frames.items():
        candles_by_timeframe[timeframe] = [
            Candle(
                symbol="EURUSD", timeframe=timeframe,
                opened_at=as_of - timedelta(minutes=(20 - index) * minutes),
                closed_at=as_of - timedelta(minutes=(19 - index) * minutes),
                open=1.095, high=1.100, low=1.090, close=1.096,
            )
            for index in range(20)
        ]
    pivot = datetime(2026, 12, 16, 11, 30, tzinfo=UTC)
    swings = (
        SwingPoint("HIGH", 1.15, pivot, pivot, 10),
        SwingPoint("LOW", 1.05, pivot, pivot, 11),
    )
    structures = {
        timeframe: MarketStructureResult(
            symbol="EURUSD", timeframe=timeframe, as_of=as_of,
            swings=swings if timeframe == "5m" else (),
            breaks=(), equal_levels=(), sweeps=(), zones=(),
            regime="BULLISH", displacements=(), limitations=(),
        )
        for timeframe in frames
    }
    patterns = [{
        "type": "CANDLESTICK", "direction": "BULLISH", "status": "CONFIRMED",
        "name": "Bullish Engulfing",
    }]
    result = build_style_trade_plan(
        style="CLASSIC_INTRADAY",
        candles_by_timeframe=candles_by_timeframe,
        structures=structures, patterns=patterns,
        pivot_levels=[
            {"period": "INTRADAY_15M", "family": "CLASSIC", "level": "S1", "price": 1.09},
            {"period": "INTRADAY_15M", "family": "CLASSIC", "level": "R1", "price": 1.12},
            {"period": "INTRADAY_15M", "family": "CLASSIC", "level": "R2", "price": 1.15},
        ],
        pivot_confluence_score=80,
    )
    assert result["status"] == "PROVISIONAL"
    assert result["signal_qualification"] == "PROVISIONAL_ONLY"


def test_conditional_plan_requires_minimum_multi_timeframe_pivot_score():
    as_of = datetime(2026, 12, 16, 12, tzinfo=UTC)
    frames = {"1h": 60, "15m": 15, "5m": 5}
    candles_by_timeframe = {
        timeframe: [
            Candle(
                symbol="EURUSD", timeframe=timeframe,
                opened_at=as_of - timedelta(minutes=(20 - index) * minutes),
                closed_at=as_of - timedelta(minutes=(19 - index) * minutes),
                open=1.095, high=1.100, low=1.090, close=1.096,
            )
            for index in range(20)
        ]
        for timeframe, minutes in frames.items()
    }
    structures = {
        timeframe: MarketStructureResult(
            symbol="EURUSD", timeframe=timeframe, as_of=as_of,
            swings=(), breaks=(), equal_levels=(), sweeps=(), zones=(),
            regime="BULLISH", displacements=(), limitations=(),
        )
        for timeframe in frames
    }
    result = build_style_trade_plan(
        style="CLASSIC_INTRADAY",
        candles_by_timeframe=candles_by_timeframe,
        structures=structures, patterns=[{
            "type": "CANDLESTICK", "direction": "BULLISH", "status": "CONFIRMED"
        }],
        pivot_levels=[], pivot_confluence_score=49,
    )
    assert result["status"] == "WAIT"
    assert "below 50" in result["reason"]

def test_unvalidated_pattern_can_only_produce_labelled_provisional_levels():
    as_of = datetime(2026, 12, 16, 12, tzinfo=UTC)
    frames = {"1h": 60, "15m": 15, "5m": 5}
    candles_by_timeframe = {
        timeframe: [
            Candle(
                symbol="EURUSD", timeframe=timeframe,
                opened_at=as_of - timedelta(minutes=(20 - index) * minutes),
                closed_at=as_of - timedelta(minutes=(19 - index) * minutes),
                open=1.095, high=1.100, low=1.090, close=1.096,
            )
            for index in range(20)
        ]
        for timeframe, minutes in frames.items()
    }
    pivot_time = as_of - timedelta(minutes=30)
    entry_swings = (
        SwingPoint("HIGH", 1.15, pivot_time, pivot_time, 10),
        SwingPoint("LOW", 1.05, pivot_time, pivot_time, 11),
    )
    structures = {
        timeframe: MarketStructureResult(
            symbol="EURUSD", timeframe=timeframe, as_of=as_of,
            swings=entry_swings if timeframe == "5m" else (),
            breaks=(), equal_levels=(), sweeps=(), zones=(),
            regime="BULLISH", displacements=(), limitations=(),
        )
        for timeframe in frames
    }
    levels = [
        {"period": "INTRADAY_15M", "family": "CLASSIC", "level": "S1", "price": 1.09},
        {"period": "INTRADAY_15M", "family": "CAMARILLA", "level": "S1", "price": 1.091},
        {"period": "INTRADAY_15M", "family": "CLASSIC", "level": "R1", "price": 1.12},
        {"period": "INTRADAY_15M", "family": "CLASSIC", "level": "R2", "price": 1.15},
        {"period": "DAILY", "family": "CLASSIC", "level": "R1", "price": 1.16},
        {"period": "WEEKLY", "family": "CLASSIC", "level": "R1", "price": 1.17},
    ]
    patterns = [{
        "type": "CANDLESTICK", "direction": "BULLISH", "status": "CONFIRMED",
        "name": "Bullish Engulfing",
    }]
    provisional = build_style_trade_plan(
        style="CLASSIC_INTRADAY", candles_by_timeframe=candles_by_timeframe,
        structures=structures, patterns=patterns, pivot_levels=levels,
        validation_registry={}, validated_pattern_signal=False,
        pivot_confluence_score=80,
    )
    assert provisional["status"] == "PROVISIONAL"
    assert provisional["signal_qualification"] == "PROVISIONAL_ONLY"
    assert all(provisional[key] > 0 for key in ("entry", "tp1", "tp2", "sl"))
    assert provisional["tp2"] > provisional["tp1"] > provisional["entry"] > provisional["sl"]


def test_backtest_qualified_pattern_can_promote_a_provisional_plan():
    as_of = datetime(2026, 12, 16, 12, tzinfo=UTC)
    frames = {"1h": 60, "15m": 15, "5m": 5}
    candles_by_timeframe = {
        timeframe: [
            Candle(
                symbol="EURUSD", timeframe=timeframe,
                opened_at=as_of - timedelta(minutes=(20 - index) * minutes),
                closed_at=as_of - timedelta(minutes=(19 - index) * minutes),
                open=1.095, high=1.100, low=1.090, close=1.096,
            )
            for index in range(20)
        ]
        for timeframe, minutes in frames.items()
    }
    pivot_time = as_of - timedelta(minutes=30)
    entry_swings = (
        SwingPoint("HIGH", 1.15, pivot_time, pivot_time, 10),
        SwingPoint("LOW", 1.05, pivot_time, pivot_time, 11),
    )
    structures = {
        timeframe: MarketStructureResult(
            symbol="EURUSD", timeframe=timeframe, as_of=as_of,
            swings=entry_swings if timeframe == "5m" else (),
            breaks=(), equal_levels=(), sweeps=(), zones=(),
            regime="BULLISH", displacements=(), limitations=(),
        )
        for timeframe in frames
    }
    record = {
        "kind": "STRATEGY_BACKTEST", "closed_trades": 36,
        "net_expectancy": 0.001, "profit_factor": 1.4,
        "out_of_sample": True, "costs_included": True,
        "dataset_id": "eurusd-1m-oos-v1", "report_id": "report-001",
    }
    result = build_style_trade_plan(
        style="CLASSIC_INTRADAY", candles_by_timeframe=candles_by_timeframe,
        structures=structures,
        patterns=[{
            "type": "CANDLESTICK", "direction": "BULLISH", "status": "CONFIRMED",
            "name": "Bullish Engulfing",
        }],
        pivot_levels=[
            {"period": "INTRADAY_15M", "family": "CLASSIC", "level": "S1", "price": 1.09},
            {"period": "INTRADAY_15M", "family": "CLASSIC", "level": "R1", "price": 1.12},
            {"period": "INTRADAY_15M", "family": "CLASSIC", "level": "R2", "price": 1.15},
        ],
        validation_registry={"CANDLESTICK": record},
        validated_pattern_signal=True, pivot_confluence_score=80,
    )
    assert result["status"] == "CONDITIONAL"
    assert result["signal_qualification"] == "STRATEGY_BACKTEST_VALIDATED"


def test_bearish_plan_skips_near_duplicate_targets_and_uses_next_distinct_level():
    as_of = datetime(2026, 12, 16, 12, tzinfo=UTC)
    frames = {"1h": 60, "15m": 15, "5m": 5}
    candles_by_timeframe = {
        timeframe: [
            Candle(
                symbol="GBPUSD", timeframe=timeframe,
                opened_at=as_of - timedelta(minutes=(20 - index) * minutes),
                closed_at=as_of - timedelta(minutes=(19 - index) * minutes),
                open=1.105, high=1.110, low=1.100, close=1.104,
            )
            for index in range(20)
        ]
        for timeframe, minutes in frames.items()
    }
    pivot_time = as_of - timedelta(minutes=30)
    entry_swings = (
        SwingPoint("HIGH", 1.15, pivot_time, pivot_time, 10),
        SwingPoint("LOW", 1.05, pivot_time, pivot_time, 11),
    )
    structures = {
        timeframe: MarketStructureResult(
            symbol="GBPUSD", timeframe=timeframe, as_of=as_of,
            swings=entry_swings if timeframe == "5m" else (),
            breaks=(), equal_levels=(), sweeps=(), zones=(),
            regime="BEARISH", displacements=(), limitations=(),
        )
        for timeframe in frames
    }
    levels = [
        {"period": "INTRADAY_15M", "family": "CLASSIC", "level": "R1", "price": 1.11},
        {"period": "INTRADAY_15M", "family": "CAMARILLA", "level": "R1", "price": 1.09},
        {"period": "DAILY", "family": "CLASSIC", "level": "S1", "price": 1.089},
        {"period": "WEEKLY", "family": "CLASSIC", "level": "S2", "price": 1.07},
    ]
    result = build_style_trade_plan(
        style="CLASSIC_INTRADAY",
        candles_by_timeframe=candles_by_timeframe,
        structures=structures,
        patterns=[{
            "type": "CANDLESTICK", "direction": "BEARISH",
            "status": "CONFIRMED", "name": "Bearish Engulfing",
        }],
        pivot_levels=levels,
        pivot_confluence_score=80,
    )
    assert result["status"] == "PROVISIONAL"
    assert result["direction"] == "BEARISH"
    assert result["tp1"] == 1.09
    assert result["tp2"] == 1.07
    assert (result["tp2"] - result["tp1"]) <= -0.25 * (result["entry"] - result["sl"])
