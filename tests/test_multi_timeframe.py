from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai import models
from silent_pattern_ai import multi_timeframe as mtf
from silent_pattern_ai.coverage import CandleSource, assess_series_coverage


DURATIONS = {"1d": 86400, "4h": 14400, "1h": 3600, "15m": 900, "5m": 300}


def series(timeframe, as_of, *, direction="BULLISH", count=7):
    if direction == "BULLISH":
        highs = [10, 12, 15, 13, 14, 12, 18]
        lows = [5, 7, 9, 8, 9, 7, 9]
        opens = [7, 9, 10, 10, 11, 9, 10]
        closes = [8, 10, 14, 11, 12, 10, 16]
    else:
        highs = [20, 18, 15, 17, 19, 16, 15]
        lows = [15, 13, 10, 12, 14, 8, 8]
        opens = [17, 16, 12, 14, 16, 12, 10]
        closes = [18, 14, 11, 16, 17, 9, 9]
    seconds = DURATIONS[timeframe]
    rows = []
    for index in range(count):
        offset = count - index
        opened = as_of - timedelta(seconds=seconds * offset)
        rows.append(models.Candle(
            "BTCUSDT", timeframe, opened, opened + timedelta(seconds=seconds),
            opens[index], highs[index], lows[index], closes[index], None,
            tick_volume=100 + index, volume_source="BiQuote",
        ))
    return rows


def all_series(as_of, *, bearish_timeframes=()):
    return {
        timeframe: series(
            timeframe, as_of,
            direction="BEARISH" if timeframe in bearish_timeframes else "BULLISH",
        )
        for timeframe in mtf.DEFAULT_TIMEFRAMES
    }


def test_all_five_timeframes_align_bullish_only_from_closed_structure():
    as_of = datetime(2026, 1, 10, tzinfo=UTC)
    result = mtf.analyze_multi_timeframe(all_series(as_of), as_of=as_of)
    assert result.status == "ALIGNED"
    assert result.overall_bias == "BULLISH"
    assert result.higher_timeframe_bias == "BULLISH"
    assert result.alignment_count == 5
    assert [item.timeframe for item in result.timeframes] == list(mtf.DEFAULT_TIMEFRAMES)


def test_conflicting_lower_timeframe_forces_wait_instead_of_false_confluence():
    as_of = datetime(2026, 1, 10, tzinfo=UTC)
    result = mtf.analyze_multi_timeframe(
        all_series(as_of, bearish_timeframes=("5m",)), as_of=as_of
    )
    assert result.status == "WAIT"
    assert result.overall_bias == "MIXED"
    assert result.higher_timeframe_bias == "BULLISH"
    assert result.alignment_count == 0


def test_missing_timeframe_forces_wait_and_is_reported():
    as_of = datetime(2026, 1, 10, tzinfo=UTC)
    data = all_series(as_of)
    del data["15m"]
    result = mtf.analyze_multi_timeframe(data, as_of=as_of)
    assert result.status == "WAIT"
    assert result.overall_bias == "UNAVAILABLE"
    assert next(item for item in result.timeframes if item.timeframe == "15m").status == "MISSING"


def test_short_history_is_not_promoted_to_a_bias():
    as_of = datetime(2026, 1, 10, tzinfo=UTC)
    data = all_series(as_of)
    data["5m"] = series("5m", as_of, count=3)
    result = mtf.analyze_multi_timeframe(data, as_of=as_of)
    item = next(item for item in result.timeframes if item.timeframe == "5m")
    assert item.status == "INSUFFICIENT_HISTORY"
    assert item.bias == "UNAVAILABLE"
    assert result.status == "WAIT"


def test_rejects_future_candle_and_mismatched_timeframe_key():
    as_of = datetime(2026, 1, 10, tzinfo=UTC)
    data = all_series(as_of)
    last = data["5m"][-1]
    data["5m"][-1] = models.Candle(
        last.symbol, last.timeframe, last.opened_at,
        last.closed_at + timedelta(minutes=5),
        last.open, last.high, last.low, last.close, last.volume,
        tick_volume=last.tick_volume,
    )
    with pytest.raises(ValueError, match="future"):
        mtf.analyze_multi_timeframe(data, as_of=as_of)

    data = all_series(as_of)
    data["5m"] = series("15m", as_of)
    with pytest.raises(ValueError, match="does not match"):
        mtf.analyze_multi_timeframe(data, as_of=as_of)


def test_requires_timezone_aware_as_of():
    with pytest.raises(ValueError, match="timezone-aware"):
        mtf.analyze_multi_timeframe({}, as_of=datetime(2026, 1, 10))

def test_coverage_reports_are_attached_and_stale_frames_force_wait():
    as_of = datetime(2026, 1, 10, tzinfo=UTC)
    data = all_series(as_of)
    intervals = {"1d": 86400, "4h": 14400, "1h": 3600, "15m": 900, "5m": 300}
    reports = {
        timeframe: assess_series_coverage(
            candles, source=CandleSource("BiQuote", "REST", as_of, "caller-calendar-v1"),
            as_of=as_of, expected_interval=timedelta(seconds=intervals[timeframe]),
            maximum_age=timedelta(seconds=intervals[timeframe] * 2),
        ) for timeframe, candles in data.items()
    }
    result = mtf.analyze_multi_timeframe(data, as_of=as_of, coverage_by_timeframe=reports)
    assert result.status == "ALIGNED"
    assert result.timeframes[0].provider == "BiQuote"
    assert result.timeframes[0].coverage_status == "READY"
    assert result.timeframes[0].freshness == "FRESH"
    stale = dict(reports)
    stale["5m"] = assess_series_coverage(
        data["5m"], source=CandleSource("BiQuote", "REST", as_of, "caller-calendar-v1"),
        as_of=as_of + timedelta(minutes=30), expected_interval=timedelta(minutes=5),
        maximum_age=timedelta(minutes=10),
    )
    result = mtf.analyze_multi_timeframe(data, as_of=as_of, coverage_by_timeframe=stale)
    assert result.status == "WAIT"
    assert next(item for item in result.timeframes if item.timeframe == "5m").status == "STALE"


def test_confirmed_pattern_evidence_is_exposed_but_not_used_as_extra_meter_vote():
    as_of = datetime(2026, 1, 10, tzinfo=UTC)
    data = all_series(as_of)
    baseline = mtf.analyze_multi_timeframe(data, as_of=as_of)
    confirmed = models.PatternEvidence(
        "BULLISH_FVG", "fvg.detector", "1.0", "BTCUSDT", "1h",
        models.SignalStatus.CONFIRMED, as_of, evidence=("three-candle gap",),
    )
    developing = models.PatternEvidence(
        "BULLISH_GARTLEY", "harmonic.detector", "1.0", "BTCUSDT", "1h",
        models.SignalStatus.DEVELOPING, as_of,
    )
    result = mtf.analyze_multi_timeframe(
        data, as_of=as_of, pattern_evidence_by_timeframe={"1h": (confirmed, developing, confirmed)},
    )
    hourly = next(item for item in result.timeframes if item.timeframe == "1h")
    assert hourly.confirmed_patterns == ("BULLISH_FVG",)
    assert result.directional_meter.score == baseline.directional_meter.score
