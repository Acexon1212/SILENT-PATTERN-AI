from datetime import UTC, datetime, timedelta

from silent_pattern_ai.data_quality import validate_candle, validate_candle_series
from silent_pattern_ai.models import Candle


def candle(opened_at: datetime | None = None, **overrides: float) -> Candle:
    opened = opened_at or datetime(2026, 1, 1, tzinfo=UTC)
    values = {
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "opened_at": opened,
        "closed_at": opened + timedelta(hours=1),
        "open": 100.0,
        "high": 110.0,
        "low": 90.0,
        "close": 105.0,
        "volume": 12.0,
    }
    values.update(overrides)
    return Candle(**values)


def test_valid_candle_passes() -> None:
    assert validate_candle(candle()) == []


def test_invalid_ohlc_relationship_is_rejected() -> None:
    errors = validate_candle(candle(low=106.0))
    assert "low must be <= open and close" in errors


def test_negative_volume_is_rejected() -> None:
    assert "volume must be non-negative" in validate_candle(candle(volume=-1.0))


def test_series_must_be_chronological_and_non_overlapping() -> None:
    first = candle()
    second = candle(datetime(2026, 1, 1, 0, 30, tzinfo=UTC))
    errors = validate_candle_series([first, second])
    assert any("not strictly chronological" in error for error in errors)
    assert any("intervals overlap" in error for error in errors)


def test_empty_series_is_rejected() -> None:
    assert validate_candle_series([]) == ["candle series is empty"]
