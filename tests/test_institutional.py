from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.institutional import detect_fair_value_gaps, detect_order_blocks
from silent_pattern_ai.models import Candle


def make_bars(rows):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    result = []
    for index, (open_, high, low, close) in enumerate(rows):
        opened = start + timedelta(hours=index)
        result.append(Candle("BTCUSDT", "1h", opened, opened + timedelta(hours=1),
                             open_, high, low, close, 100.0))
    return result


def test_bullish_fvg_uses_three_closed_candles_and_records_zone():
    candles = make_bars([(10, 12, 9, 11), (11, 14, 10, 13), (14, 16, 13, 15)])
    gap = detect_fair_value_gaps(candles, as_of=candles[-1].closed_at)[0]
    assert (gap.direction, gap.lower, gap.upper) == ("BULLISH", 12, 13)
    assert gap.confirmed_at == candles[2].closed_at
    assert gap.status == "ACTIVE"


def test_bearish_fvg_detected():
    candles = make_bars([(15, 16, 14, 15), (14, 15, 11, 12), (10, 11, 8, 9)])
    gap = detect_fair_value_gaps(candles, as_of=candles[-1].closed_at)[0]
    assert (gap.direction, gap.lower, gap.upper) == ("BEARISH", 11, 14)


def test_fvg_touch_and_full_fill_are_distinguished():
    candles = make_bars([
        (10, 12, 9, 11), (11, 14, 10, 13), (14, 16, 13, 15),
        (14, 15, 12.5, 14), (13, 14, 11, 12),
    ])
    gap = detect_fair_value_gaps(candles, as_of=candles[-1].closed_at)[0]
    assert gap.first_touch_at == candles[3].closed_at
    assert gap.fully_filled_at == candles[4].closed_at
    assert gap.status == "FILLED"


def test_fvg_not_confirmed_before_third_candle_closes():
    candles = make_bars([
        (10, 12, 9, 11), (11, 14, 10, 13), (14, 16, 13, 15),
    ])
    with pytest.raises(ValueError, match="forming or future"):
        detect_fair_value_gaps(candles, as_of=candles[1].closed_at)


def test_no_gap_when_wicks_overlap():
    candles = make_bars([(10, 12, 9, 11), (11, 14, 10, 13), (13, 14, 11, 12)])
    assert detect_fair_value_gaps(candles, as_of=candles[-1].closed_at) == ()


def test_bullish_order_block_uses_nearest_prior_bearish_candle():
    candles = make_bars([
        (10, 11, 9, 10.5), (10.5, 11, 9, 9.5),
        (9.5, 11, 9, 10), (10, 11, 9, 9.5), (9, 20, 8.5, 19),
    ])
    blocks = detect_order_blocks(candles, as_of=candles[-1].closed_at,
                                 atr_period=2, displacement_atr_multiple=1.4)
    assert len(blocks) == 1
    block = blocks[0]
    assert block.direction == "BULLISH"
    assert block.source_candle_at == candles[3].opened_at
    assert block.confirmed_at == candles[4].closed_at
    assert block.lower == 9 and block.upper == 11


def test_order_block_invalidation_is_only_after_later_closed_candle():
    candles = make_bars([
        (10, 11, 9, 10.5), (10.5, 11, 9, 9.5),
        (9.5, 11, 9, 10), (10, 11, 9, 9.5),
        (9, 20, 8.5, 19), (8, 9, 7, 7.5),
    ])
    blocks = detect_order_blocks(candles, as_of=candles[-1].closed_at,
                                 atr_period=2, displacement_atr_multiple=1.4)
    assert blocks[0].invalidated_at == candles[5].closed_at
    assert blocks[0].status == "INVALIDATED"


def test_rejects_mixed_symbols_and_invalid_parameters():
    candles = make_bars([(10, 11, 9, 10), (10, 11, 9, 10), (10, 11, 9, 10)])
    bad = Candle("ETHUSDT", "1h", candles[-1].closed_at,
                 candles[-1].closed_at + timedelta(hours=1), 10, 11, 9, 10, 1)
    with pytest.raises(ValueError, match="one symbol"):
        detect_fair_value_gaps([*candles, bad], as_of=bad.closed_at)
    with pytest.raises(ValueError, match="must be positive"):
        detect_order_blocks(candles, as_of=candles[-1].closed_at, search_back=0)


def test_institutional_patterns_accept_unavailable_volume_without_fabricating_zero():
    from dataclasses import replace

    candles = [replace(candle, volume=None, tick_volume=412, volume_source="BiQuote")
               for candle in make_bars([
                   (10, 12, 9, 11), (11, 14, 10, 13), (14, 16, 13, 15),
               ])]
    gaps = detect_fair_value_gaps(candles, as_of=candles[-1].closed_at)
    assert len(gaps) == 1
    assert candles[0].volume is None
    assert candles[0].tick_volume == 412
