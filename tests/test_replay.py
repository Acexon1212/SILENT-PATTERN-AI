from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.candlestick import CandlestickPatternDetector
from silent_pattern_ai.models import Candle
from silent_pattern_ai.replay import replay_detector


def bar(hour: int, open_price: float, high: float, low: float, close: float) -> Candle:
    opened = datetime(2026, 1, 1, hour, tzinfo=UTC)
    return Candle(
        "BTCUSDT", "1h", opened, opened + timedelta(hours=1),
        open_price, high, low, close, 5.0
    )


def test_replay_emits_engulfing_only_when_second_bar_closes() -> None:
    candles = (
        bar(0, 105, 107, 98, 100),
        bar(1, 99, 108, 97, 106),
        bar(2, 106, 110, 104, 108),
    )
    observations = replay_detector(candles, CandlestickPatternDetector())
    assert len(observations) == 1
    assert observations[0].candle_index == 1
    assert observations[0].as_of == candles[1].closed_at
    assert observations[0].evidence.observed_at == candles[1].closed_at


def test_replay_rejects_overlapping_or_invalid_series() -> None:
    candles = (
        bar(0, 105, 107, 98, 100),
        Candle(
            "BTCUSDT", "1h",
            datetime(2026, 1, 1, 0, 30, tzinfo=UTC),
            datetime(2026, 1, 1, 1, 30, tzinfo=UTC),
            99, 108, 97, 106, 5.0,
        ),
    )
    with pytest.raises(ValueError, match="invalid replay candle series"):
        replay_detector(candles, CandlestickPatternDetector())


def test_replay_rejects_empty_series() -> None:
    with pytest.raises(ValueError, match="invalid replay candle series"):
        replay_detector((), CandlestickPatternDetector())
