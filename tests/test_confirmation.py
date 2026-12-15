from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.confirmation import closed_candles, is_closed
from silent_pattern_ai.models import Candle


def make_candle() -> Candle:
    opened = datetime(2026, 1, 1, tzinfo=UTC)
    return Candle("BTCUSDT", "1h", opened, opened + timedelta(hours=1), 100, 110, 90, 105, 1)


def test_candle_is_not_closed_before_close_time() -> None:
    candle = make_candle()
    assert not is_closed(candle, candle.closed_at - timedelta(seconds=1))


def test_candle_is_closed_at_close_time() -> None:
    candle = make_candle()
    assert is_closed(candle, candle.closed_at)


def test_closed_candles_filters_open_candles() -> None:
    candle = make_candle()
    assert closed_candles([candle], candle.closed_at - timedelta(seconds=1)) == []
    assert closed_candles([candle], candle.closed_at) == [candle]


def test_naive_as_of_is_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        closed_candles([make_candle()], datetime(2026, 1, 1, 1))
