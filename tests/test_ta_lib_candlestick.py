from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.detectors import EvaluationContext
from silent_pattern_ai.models import Candle, SignalStatus
from silent_pattern_ai.ta_lib_candlestick import TaLibEngulfingDetector


def make_candles(count: int = 3) -> tuple[Candle, ...]:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    return tuple(
        Candle(
            "BTCUSDT",
            "1h",
            start + timedelta(hours=index),
            start + timedelta(hours=index + 1),
            100.0 + index,
            105.0 + index,
            95.0 + index,
            101.0 + index,
            10.0,
        )
        for index in range(count)
    )


def context(count: int = 3) -> EvaluationContext:
    candles = make_candles(count)
    return EvaluationContext(
        "BTCUSDT", "1h", candles[-1].closed_at, candles
    )


@pytest.mark.parametrize(
    ("raw_value", "expected_name"),
    [(100, "Bullish Engulfing (TA-Lib)"), (80, "Bullish Engulfing (TA-Lib)"),
     (-100, "Bearish Engulfing (TA-Lib)"), (-80, "Bearish Engulfing (TA-Lib)")],
)
def test_maps_talib_signed_pattern_codes(raw_value: int, expected_name: str) -> None:
    detector = TaLibEngulfingDetector(
        pattern_function=lambda opens, highs, lows, closes: [0, 0, raw_value]
    )

    evidence = detector.detect(context())

    assert len(evidence) == 1
    assert evidence[0].pattern_name == expected_name
    assert evidence[0].status is SignalStatus.CONFIRMED
    assert evidence[0].observed_at == context().candles[-1].closed_at
    assert any(str(raw_value) in item for item in evidence[0].evidence)


def test_zero_code_produces_no_pattern() -> None:
    detector = TaLibEngulfingDetector(
        pattern_function=lambda opens, highs, lows, closes: [0, 0, 0]
    )
    assert detector.detect(context()) == ()


def test_requires_talib_lookback_history() -> None:
    called = False

    def should_not_run(opens, highs, lows, closes):
        nonlocal called
        called = True
        return [0, 0]

    detector = TaLibEngulfingDetector(pattern_function=should_not_run)
    assert detector.detect(context(count=2)) == ()
    assert called is False


def test_passes_only_context_candles_to_library() -> None:
    seen = {}

    def capture(opens, highs, lows, closes):
        seen["lengths"] = (len(opens), len(highs), len(lows), len(closes))
        seen["last_close"] = closes[-1]
        return [0, 0, 0]

    detector = TaLibEngulfingDetector(pattern_function=capture)
    detector.detect(context())

    assert seen == {"lengths": (3, 3, 3, 3), "last_close": 103.0}


def test_rejects_mismatched_library_output_length() -> None:
    detector = TaLibEngulfingDetector(
        pattern_function=lambda opens, highs, lows, closes: [0]
    )
    with pytest.raises(ValueError, match="output length"):
        detector.detect(context())
