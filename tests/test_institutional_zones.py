from datetime import UTC, datetime, timedelta

from silent_pattern_ai.institutional_zones import (
    calculate_dealing_range,
    detect_breaker_blocks,
    detect_liquidity_pools,
)
from silent_pattern_ai.models import Candle


def bars(rows):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    return [
        Candle("BTCUSDT", "1h", start + timedelta(hours=i),
               start + timedelta(hours=i + 1), *row, 100.0)
        for i, row in enumerate(rows)
    ]


def test_dealing_range_uses_only_confirmed_swings():
    candles = bars([
        (10, 11, 9, 10), (10, 12, 9.5, 11), (11, 15, 10, 14),
        (14, 14.5, 11, 12), (12, 13, 8, 9), (9, 11, 8.5, 10),
    ])
    result = calculate_dealing_range(candles, as_of=candles[-1].closed_at,
                                     left_bars=1, right_bars=1)
    assert result is not None
    assert result.low < result.equilibrium < result.high
    assert result.premium_low == result.discount_high == result.equilibrium


def test_no_dealing_range_when_no_confirmed_swing_pair():
    candles = bars([(10, 11, 9, 10), (10, 11, 9, 10)])
    assert calculate_dealing_range(candles, as_of=candles[-1].closed_at) is None


def test_liquidity_pools_need_equal_confirmed_pivots():
    candles = bars([
        (10, 11, 9, 10), (10, 12, 9.5, 11),
        (11, 11.5, 10, 10.5), (10.5, 12.005, 9.8, 11),
        (11, 11, 9, 10),
    ])
    pools = detect_liquidity_pools(candles, as_of=candles[-1].closed_at,
                                   left_bars=1, right_bars=1,
                                   equal_tolerance=0.001)
    assert any(pool.kind == "BUY_SIDE" for pool in pools)


def test_breaker_requires_invalidation_then_later_retest():
    candles = bars([
        (10, 11, 9, 10.5), (10.5, 11, 9, 9.5),
        (9.5, 11, 9, 10), (10, 11, 9, 9.5),
        (9, 20, 8.5, 19), (8, 9, 7, 7.5),
        (8, 10, 7.5, 9),
    ])
    breakers = detect_breaker_blocks(
        candles, as_of=candles[-1].closed_at, atr_period=2,
        displacement_atr_multiple=1.4,
    )
    assert breakers
    assert breakers[0].direction == "BEARISH"
    assert breakers[0].status == "RETESTED"
    assert breakers[0].invalidated_at == candles[5].closed_at
    assert breakers[0].retested_at == candles[6].closed_at


def test_breaker_waits_when_no_post_invalidation_retest():
    candles = bars([
        (10, 11, 9, 10.5), (10.5, 11, 9, 9.5),
        (9.5, 11, 9, 10), (10, 11, 9, 9.5),
        (9, 20, 8.5, 19), (8, 9, 7, 7.5),
    ])
    breakers = detect_breaker_blocks(
        candles, as_of=candles[-1].closed_at, atr_period=2,
        displacement_atr_multiple=1.4,
    )
    assert breakers
    assert breakers[0].status == "WAITING_FOR_RETEST"
    assert breakers[0].retested_at is None
