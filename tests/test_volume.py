from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.models import Candle
from silent_pattern_ai.volume import detect_relative_volume


def candles(values, *, measure="volume", source="BiQuote"):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    rows = []
    for index, value in enumerate(values):
        rows.append(Candle(
            symbol="EURUSD",
            timeframe="1h",
            opened_at=start + timedelta(hours=index),
            closed_at=start + timedelta(hours=index + 1),
            open=1.0,
            high=1.1,
            low=0.9,
            close=1.0,
            volume=value if measure == "volume" else None,
            tick_volume=value if measure == "tick_volume" else None,
            volume_source=source,
        ))
    return rows


def test_detects_elevated_tick_activity_without_calling_it_traded_volume():
    rows = candles([100, 120, 360], measure="tick_volume")
    result = detect_relative_volume(
        rows, as_of=rows[-1].closed_at, measure="tick_volume", lookback=2
    )
    assert len(result) == 1
    assert result[0].status == "ELEVATED"
    assert result[0].relative_value == pytest.approx(360 / 110)
    assert result[0].measure == "tick_volume"
    assert result[0].source == "BiQuote"


def test_provider_volume_and_tick_volume_are_never_mixed():
    rows = candles([0, 0, 500], measure="tick_volume")
    rows[0] = Candle(**{**rows[0].__dict__}) if hasattr(rows[0], "__dict__") else rows[0]
    # Provider-reported zeroes are distinct from the available tick-count series.
    rows = [
        Candle(
            symbol=row.symbol, timeframe=row.timeframe,
            opened_at=row.opened_at, closed_at=row.closed_at,
            open=row.open, high=row.high, low=row.low, close=row.close,
            volume=0, tick_volume=row.tick_volume, volume_source="BiQuote",
        )
        for row in rows
    ]
    result = detect_relative_volume(
        rows, as_of=rows[-1].closed_at, measure="volume", lookback=2
    )
    assert result[0].status == "ZERO_BASELINE"
    assert result[0].relative_value is None


def test_missing_measurement_stays_unavailable():
    rows = candles([10, 20, None], measure="volume")
    result = detect_relative_volume(rows, as_of=rows[-1].closed_at, lookback=2)
    assert result[0].status == "UNAVAILABLE"
    assert result[0].relative_value is None


def test_rejects_forming_or_future_candles():
    rows = candles([10, 20, 30])
    with pytest.raises(ValueError, match="future"):
        detect_relative_volume(
            rows, as_of=rows[-1].opened_at, lookback=2
        )


def test_requires_timezone_aware_as_of():
    rows = candles([10, 20, 30])
    with pytest.raises(ValueError, match="timezone-aware"):
        detect_relative_volume(rows, as_of=datetime(2026, 1, 2), lookback=2)
