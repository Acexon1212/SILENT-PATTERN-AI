from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.coverage import CandleSource, assess_series_coverage
from silent_pattern_ai.models import Candle


def bars(start, count=3):
    return [
        Candle("BTCUSDT", "5m", start + timedelta(minutes=5 * i),
               start + timedelta(minutes=5 * (i + 1)), 10, 12, 9, 11)
        for i in range(count)
    ]


def assess(candles, as_of, **kwargs):
    return assess_series_coverage(
        candles, source=CandleSource("BiQuote", "REST", as_of),
        as_of=as_of, expected_interval=timedelta(minutes=5),
        maximum_age=timedelta(minutes=10), **kwargs,
    )


def test_reports_provider_provenance_and_fresh_complete_series():
    now = datetime(2026, 1, 1, 0, 15, tzinfo=UTC)
    report = assess(bars(now - timedelta(minutes=15)), now)
    assert report.provider == "BiQuote"
    assert report.feed == "REST"
    assert report.status == "READY"
    assert report.freshness == "FRESH"
    assert report.gap_count == 0


def test_detects_missing_candle_gap():
    now = datetime(2026, 1, 1, 0, 20, tzinfo=UTC)
    data = bars(now - timedelta(minutes=20))
    report = assess([data[0], data[2], data[3] if len(data) > 3 else bars(now - timedelta(minutes=5))[0]], now)
    assert report.gap_count == 1
    assert report.status == "INCOMPLETE"


def test_stale_data_is_not_ready():
    now = datetime(2026, 1, 1, 1, 0, tzinfo=UTC)
    report = assess(bars(now - timedelta(minutes=30)), now)
    assert report.freshness == "STALE"
    assert report.status == "STALE"


def test_rejects_future_or_overlapping_candles():
    now = datetime(2026, 1, 1, 0, 15, tzinfo=UTC)
    data = bars(now - timedelta(minutes=15))
    future = Candle("BTCUSDT", "5m", now, now + timedelta(minutes=5), 10, 12, 9, 11)
    with pytest.raises(ValueError, match="") if False else pytest.raises(Exception):
        assess([*data, future], now)
    overlap = Candle("BTCUSDT", "5m", data[1].opened_at, data[2].closed_at, 10, 12, 9, 11)
    report = assess([data[0], data[1], overlap], now)
    assert report.status == "INVALID"


def test_explicit_session_windows_report_missing_or_misaligned():
    now = datetime(2026, 1, 1, 0, 15, tzinfo=UTC)
    data = bars(now - timedelta(minutes=15))
    windows = [(item.opened_at, item.closed_at) for item in data]
    report = assess(data, now, expected_sessions=windows)
    assert report.session_alignment == "ALIGNED"
    incomplete = assess(data[:2], now, expected_sessions=windows)
    assert incomplete.session_alignment == "MISALIGNED"
    assert incomplete.missing_windows == 1


def test_requires_explicit_valid_limits_and_timezone():
    now = datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="positive"):
        assess_series_coverage(
            bars(now), source=CandleSource("BiQuote"), as_of=now,
            expected_interval=timedelta(0), maximum_age=timedelta(minutes=1),
        )
    with pytest.raises(ValueError, match="timezone-aware"):
        assess_series_coverage(
            bars(now), source=CandleSource("BiQuote"), as_of=datetime(2026, 1, 1),
            expected_interval=timedelta(minutes=5), maximum_age=timedelta(minutes=1),
        )
