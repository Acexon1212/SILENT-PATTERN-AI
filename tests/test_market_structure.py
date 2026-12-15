from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.market_structure import analyze_market_structure
from silent_pattern_ai.models import Candle


def bars(highs, lows=None, opens=None, closes=None):
    lows = lows or [high - 5 for high in highs]
    opens = opens or [low + 2 for low in lows]
    closes = closes or [low + 3 for low in lows]
    result = []
    start = datetime(2026, 1, 1, tzinfo=UTC)
    for index, (high, low, open_, close) in enumerate(zip(highs, lows, opens, closes, strict=True)):
        opened = start + timedelta(hours=index)
        result.append(Candle("BTCUSDT", "1h", opened, opened + timedelta(hours=1),
                             open_, high, low, close, 10))
    return result


def test_swing_high_is_confirmed_only_after_right_bars_close():
    candles = bars([10, 12, 15, 13, 11], [5, 7, 9, 7, 5])
    early = analyze_market_structure(candles[:4], as_of=candles[3].closed_at,
                                     left_bars=2, right_bars=2)
    complete = analyze_market_structure(candles, as_of=candles[-1].closed_at,
                                         left_bars=2, right_bars=2)
    assert not any(point.kind == "HIGH" for point in early.swings)
    swing = next(point for point in complete.swings if point.kind == "HIGH")
    assert swing.price == 15
    assert swing.confirmed_at == candles[4].closed_at


def test_swing_low_confirmation():
    candles = bars([15, 13, 10, 12, 14], [10, 8, 5, 7, 9])
    result = analyze_market_structure(candles, as_of=candles[-1].closed_at,
                                      left_bars=2, right_bars=2)
    assert any(point.kind == "LOW" and point.price == 5 for point in result.swings)


def test_rejects_future_or_forming_candle():
    candles = bars([10, 11, 12])
    with pytest.raises(ValueError, match="forming or future"):
        analyze_market_structure(candles, as_of=candles[1].closed_at)


def test_rejects_mixed_series():
    candles = bars([10, 11, 12])
    bad = Candle("ETHUSDT", "1h", candles[-1].opened_at + timedelta(hours=1),
                 candles[-1].closed_at + timedelta(hours=1), 10, 12, 9, 11, 1)
    with pytest.raises(ValueError, match="one symbol"):
        analyze_market_structure([*candles, bad], as_of=bad.closed_at)


def test_rejects_invalid_parameters():
    candles = bars([10, 11, 12])
    with pytest.raises(ValueError, match="must be positive"):
        analyze_market_structure(candles, as_of=candles[-1].closed_at, left_bars=0)


def test_equal_highs_are_grouped():
    highs = [10, 12, 15, 12, 11, 10, 12, 15.005, 12, 11]
    lows = [value - 4 for value in highs]
    candles = bars(highs, lows)
    result = analyze_market_structure(candles, as_of=candles[-1].closed_at,
                                      left_bars=1, right_bars=1,
                                      equal_tolerance=0.001)
    assert any(level.kind == "EQH" and len(level.members) >= 2
               for level in result.equal_levels)


def test_resistance_zone_clusters_similar_confirmed_highs():
    highs = [10, 12, 15, 12, 10, 11, 15.01, 12, 10]
    candles = bars(highs, [value - 4 for value in highs])
    result = analyze_market_structure(candles, as_of=candles[-1].closed_at,
                                      left_bars=1, right_bars=1,
                                      zone_tolerance=0.002)
    assert any(zone.kind == "RESISTANCE" and len(zone.touches) >= 2
               for zone in result.zones)


def test_displacement_requires_atr_history_and_large_body():
    highs = [11, 11, 11, 11, 11, 20]
    lows = [9, 9, 9, 9, 9, 9]
    opens = [10, 10, 10, 10, 10, 9]
    closes = [10.5, 10.5, 10.5, 10.5, 10.5, 19]
    candles = bars(highs, lows, opens, closes)
    result = analyze_market_structure(candles, as_of=candles[-1].closed_at,
                                      atr_period=3, displacement_atr_multiple=1.5)
    assert any(item.direction == "BULLISH" for item in result.displacements)


def test_wick_only_move_does_not_count_as_structure_break():
    highs = [10, 12, 15, 13, 11, 16]
    lows = [5, 7, 9, 7, 5, 8]
    opens = [7, 9, 11, 9, 7, 10]
    closes = [8, 10, 12, 10, 8, 14]
    candles = bars(highs, lows, opens, closes)
    result = analyze_market_structure(candles, as_of=candles[-1].closed_at,
                                      left_bars=2, right_bars=2)
    assert not any(item.direction == "BULLISH" and item.level == 15
                   for item in result.breaks)


def test_result_discloses_confirmation_and_method_limitations():
    candles = bars([10, 12, 15, 13, 11])
    result = analyze_market_structure(candles, as_of=candles[-1].closed_at)
    assert result.symbol == "BTCUSDT"
    assert result.timeframe == "1h"
    assert any("right-hand confirmation" in item for item in result.limitations)


def test_market_structure_accepts_unavailable_volume_as_missing_not_zero():
    from dataclasses import replace

    candles = [replace(candle, volume=None, tick_volume=25, volume_source="BiQuote")
               for candle in bars([10, 12, 15, 13, 11])]
    result = analyze_market_structure(
        candles, as_of=candles[-1].closed_at, left_bars=2, right_bars=2
    )
    assert result.timeframe == "1h"
