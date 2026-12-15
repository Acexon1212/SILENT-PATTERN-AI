from datetime import UTC, datetime, timedelta

from silent_pattern_ai.candlestick import CandlestickPatternDetector
from silent_pattern_ai.detectors import build_context
from silent_pattern_ai.models import Candle, SignalStatus


def make_candle(
    hour: int, open_price: float, high: float, low: float, close: float
) -> Candle:
    opened = datetime(2026, 1, 1, hour, tzinfo=UTC)
    return Candle(
        "BTCUSDT", "1h", opened, opened + timedelta(hours=1),
        open_price, high, low, close, 10.0
    )


def evaluate(bars: list[Candle]):
    context = build_context(
        bars,
        symbol="BTCUSDT",
        timeframe="1h",
        as_of=datetime(2026, 1, 2, tzinfo=UTC),
    )
    return CandlestickPatternDetector().detect(context)


def test_detects_bullish_body_engulfing() -> None:
    evidence = evaluate([
        make_candle(0, 105, 107, 98, 100),
        make_candle(1, 99, 108, 97, 106),
    ])
    assert len(evidence) == 1
    assert evidence[0].pattern_name == "Bullish Engulfing"
    assert evidence[0].status is SignalStatus.CONFIRMED
    assert evidence[0].observed_at == datetime(2026, 1, 1, 2, tzinfo=UTC)


def test_detects_bearish_body_engulfing() -> None:
    evidence = evaluate([
        make_candle(0, 100, 107, 98, 105),
        make_candle(1, 106, 108, 97, 99),
    ])
    assert len(evidence) == 1
    assert evidence[0].pattern_name == "Bearish Engulfing"


def test_does_not_detect_same_direction_candles() -> None:
    assert evaluate([
        make_candle(0, 100, 106, 98, 104),
        make_candle(1, 103, 108, 101, 107),
    ]) == ()


def test_does_not_detect_doji_as_engulfed_body() -> None:
    assert evaluate([
        make_candle(0, 100, 105, 98, 100),
        make_candle(1, 99, 108, 97, 106),
    ]) == ()


def test_does_not_use_unclosed_latest_candle() -> None:
    bars = [
        make_candle(0, 105, 107, 98, 100),
        make_candle(1, 99, 108, 97, 106),
    ]
    context = build_context(
        bars,
        symbol="BTCUSDT",
        timeframe="1h",
        as_of=datetime(2026, 1, 1, 1, 30, tzinfo=UTC),
    )
    assert CandlestickPatternDetector().detect(context) == ()


def test_requires_two_closed_candles() -> None:
    assert evaluate([make_candle(0, 105, 107, 98, 100)]) == ()
