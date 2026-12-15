from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.fibonacci import (
    calculate_fibonacci_from_swings,
    calculate_fibonacci_retracement,
)
from silent_pattern_ai.market_structure import SwingPoint
from silent_pattern_ai.models import Candle


def test_fibonacci_retracement_prices_from_confirmed_swings():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = [
        Candle("BTCUSDT", "1h", start + timedelta(hours=i),
               start + timedelta(hours=i + 1), *row, 1)
        for i, row in enumerate([
            (10, 11, 9, 10), (10, 12, 9.5, 11), (11, 15, 10, 14),
            (14, 14.5, 11, 12), (12, 13, 8, 9), (9, 11, 8.5, 10),
        ])
    ]
    result = calculate_fibonacci_retracement(
        candles, as_of=candles[-1].closed_at, left_bars=1, right_bars=1
    )
    assert result is not None
    assert result.direction == "DOWN"
    assert result.levels[0].price == pytest.approx(9.652)


def test_fibonacci_rejects_invalid_ratios_and_future_pivots():
    now = datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="ratios"):
        calculate_fibonacci_from_swings([], as_of=now, ratios=(1.0,))
    swings = [
        SwingPoint("LOW", 10, now, now, 0),
        SwingPoint("HIGH", 20, now + timedelta(hours=1),
                   now + timedelta(hours=2), 1),
    ]
    with pytest.raises(ValueError, match="future"):
        calculate_fibonacci_from_swings(swings, as_of=now)
