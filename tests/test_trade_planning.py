from datetime import UTC, datetime, timedelta

from silent_pattern_ai.models import Candle
from silent_pattern_ai.market_structure import analyze_market_structure
from silent_pattern_ai.trade_planning import (
    STYLE_TIMEFRAMES,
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
        "bias": "1h", "structure": "15m", "entry": "5m"
    }
    assert STYLE_TIMEFRAMES["FAST_SCALPING"] == {
        "bias": "15m", "structure": "5m", "entry": "1m"
    }
    assert STYLE_TIMEFRAMES["SLOWER_INTRADAY"] == {
        "bias": "1d", "structure": "4h", "entry": "30m"
    }


def test_pivot_families_include_all_five_requested_methods():
    levels = calculate_pivot_families(candle())
    assert {row["family"] for row in levels} == {
        "CLASSIC", "FIBONACCI", "CAMARILLA", "WOODIE", "DEMARK"
    }
    assert all(float(row["price"]) > 0 for row in levels)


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
