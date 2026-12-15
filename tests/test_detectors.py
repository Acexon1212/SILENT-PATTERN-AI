from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.detectors import EvaluationContext, build_context
from silent_pattern_ai.models import Candle


def candle(hour: int) -> Candle:
    opened = datetime(2026, 1, 1, hour, tzinfo=UTC)
    return Candle("BTCUSDT", "1h", opened, opened + timedelta(hours=1), 100, 110, 90, 105, 1)


def test_context_builder_excludes_unclosed_candle() -> None:
    bars = [candle(0), candle(1)]
    context = build_context(
        bars, symbol="BTCUSDT", timeframe="1h", as_of=datetime(2026, 1, 1, 1, 30, tzinfo=UTC)
    )
    assert context.candles == (bars[0],)


def test_context_rejects_future_bar() -> None:
    with pytest.raises(ValueError, match="not yet closed"):
        EvaluationContext(
            "BTCUSDT", "1h", datetime(2026, 1, 1, 1, 30, tzinfo=UTC), (candle(1),)
        )


def test_context_rejects_naive_time() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        build_context([], symbol="BTCUSDT", timeframe="1h", as_of=datetime(2026, 1, 1))
