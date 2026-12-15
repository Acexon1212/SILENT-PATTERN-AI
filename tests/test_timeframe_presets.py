from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai import models
from silent_pattern_ai.timeframe_presets import (
    CLASSIC_INTRADAY,
    analyze_timeframe_preset,
    fast_preset,
    slower_intraday_preset,
)

DURATIONS = {
    "1d": 86400,
    "4h": 14400,
    "1h": 3600,
    "30m": 1800,
    "15m": 900,
    "5m": 300,
    "1m": 60,
}


def candle_series(timeframe, as_of):
    highs = [10, 12, 15, 13, 14, 12, 18]
    lows = [5, 7, 9, 8, 9, 7, 9]
    opens = [7, 9, 10, 10, 11, 9, 10]
    closes = [8, 10, 14, 11, 12, 10, 16]
    seconds = DURATIONS[timeframe]
    rows = []
    for index in range(7):
        opened = as_of - timedelta(seconds=seconds * (7 - index))
        rows.append(models.Candle(
            "BTCUSDT", timeframe, opened, opened + timedelta(seconds=seconds),
            opens[index], highs[index], lows[index], closes[index], None,
            tick_volume=100 + index, volume_source="BiQuote",
        ))
    return rows


def test_classic_intraday_uses_only_1h_15m_and_5m():
    assert CLASSIC_INTRADAY.required_timeframes == ("1h", "15m", "5m")
    as_of = datetime(2026, 1, 10, tzinfo=UTC)
    candles = {
        timeframe: candle_series(timeframe, as_of)
        for timeframe in CLASSIC_INTRADAY.required_timeframes
    }
    result = analyze_timeframe_preset(candles, as_of=as_of, preset=CLASSIC_INTRADAY)
    assert result.status == "ALIGNED"
    assert result.higher_timeframe_bias == "BULLISH"
    assert tuple(item.timeframe for item in result.timeframes) == ("1h", "15m", "5m")


@pytest.mark.parametrize(
    ("context", "execution", "expected"),
    [
        ("1h", "5m", ("1h", "5m")),
        ("1h", "1m", ("1h", "1m")),
        ("15m", "5m", ("15m", "5m")),
        ("15m", "1m", ("15m", "1m")),
    ],
)
def test_fast_preset_supports_each_requested_pair(context, execution, expected):
    preset = fast_preset(context_timeframe=context, execution_timeframe=execution)
    assert preset.required_timeframes == expected
    assert preset.context_timeframes == (context,)
    assert preset.execution_timeframes == (execution,)


@pytest.mark.parametrize(
    ("context", "setup", "expected"),
    [
        ("1d", "30m", ("1d", "30m")),
        ("1d", "15m", ("1d", "15m")),
        ("4h", "30m", ("4h", "30m")),
        ("4h", "15m", ("4h", "15m")),
    ],
)
def test_slower_intraday_preset_supports_each_requested_pair(context, setup, expected):
    preset = slower_intraday_preset(context_timeframe=context, setup_timeframe=setup)
    assert preset.required_timeframes == expected
    assert preset.context_timeframes == (context,)
    assert preset.setup_timeframes == (setup,)


def test_preset_analysis_does_not_require_unselected_daily_or_four_hour_data():
    as_of = datetime(2026, 1, 10, tzinfo=UTC)
    preset = fast_preset(context_timeframe="1h", execution_timeframe="5m")
    candles = {
        timeframe: candle_series(timeframe, as_of)
        for timeframe in preset.required_timeframes
    }
    result = analyze_timeframe_preset(candles, as_of=as_of, preset=preset)
    assert result.status == "ALIGNED"
    assert result.required_count == 2
    assert result.higher_timeframe_bias == "BULLISH"


def test_preset_rejects_unlisted_timeframe_combinations():
    with pytest.raises(ValueError, match="context timeframe"):
        fast_preset(context_timeframe="4h", execution_timeframe="5m")
    with pytest.raises(ValueError, match="execution timeframe"):
        fast_preset(context_timeframe="1h", execution_timeframe="15m")
    with pytest.raises(ValueError, match="context timeframe"):
        slower_intraday_preset(context_timeframe="1h", setup_timeframe="15m")
    with pytest.raises(ValueError, match="setup timeframe"):
        slower_intraday_preset(context_timeframe="4h", setup_timeframe="5m")
