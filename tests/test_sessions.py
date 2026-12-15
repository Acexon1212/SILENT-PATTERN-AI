from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from silent_pattern_ai.models import Candle
from silent_pattern_ai.pivot_points import calculate_pivot_levels
from silent_pattern_ai.sessions import (
    aggregate_completed_period,
    aggregate_completed_session,
)


def bar(opened: datetime, *, close: float = 101, volume: float = 2) -> Candle:
    return Candle(
        "BTCUSDT", "1h", opened, opened + timedelta(hours=1),
        100, max(102, close), min(99, close), close, volume,
    )


def session_bars(start: datetime, count: int = 3) -> list[Candle]:
    return [bar(start + timedelta(hours=index), close=101 + index) for index in range(count)]


def test_aggregates_a_fully_covered_completed_session() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    bars = session_bars(start)
    result = aggregate_completed_session(
        bars,
        session_open=start,
        session_close=start + timedelta(hours=3),
        as_of=start + timedelta(hours=3),
        target_timeframe="session",
        expected_source_interval=timedelta(hours=1),
    )
    assert (result.open, result.high, result.low, result.close) == (100, 103, 99, 103)
    assert result.volume == 6
    assert result.opened_at == start
    assert result.closed_at == start + timedelta(hours=3)


def test_rejects_a_forming_session() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="not complete"):
        aggregate_completed_session(
            session_bars(start),
            session_open=start,
            session_close=start + timedelta(hours=3),
            as_of=start + timedelta(hours=2),
            target_timeframe="session",
            expected_source_interval=timedelta(hours=1),
        )


def test_rejects_a_missing_source_bar() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="contiguously"):
        aggregate_completed_session(
            [bar(start), bar(start + timedelta(hours=2))],
            session_open=start,
            session_close=start + timedelta(hours=3),
            as_of=start + timedelta(hours=3),
            target_timeframe="session",
            expected_source_interval=timedelta(hours=1),
        )


def test_rejects_duplicate_or_overlapping_bars() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="contiguously"):
        aggregate_completed_session(
            [bar(start), bar(start)],
            session_open=start,
            session_close=start + timedelta(hours=2),
            as_of=start + timedelta(hours=2),
            target_timeframe="session",
            expected_source_interval=timedelta(hours=1),
        )


def test_rejects_partial_bar_at_session_boundary() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="duration"):
        aggregate_completed_session(
            [bar(start), bar(start + timedelta(hours=1))],
            session_open=start,
            session_close=start + timedelta(hours=2),
            as_of=start + timedelta(hours=2),
            target_timeframe="session",
            expected_source_interval=timedelta(hours=1, minutes=30),
        )


def test_rejects_future_or_naive_session_boundaries() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    args = {
        "candles": session_bars(start),
        "session_open": start,
        "session_close": start + timedelta(hours=3),
        "target_timeframe": "session",
        "expected_source_interval": timedelta(hours=1),
    }
    with pytest.raises(ValueError, match="timezone-aware"):
        aggregate_completed_session(**args, as_of=datetime(2026, 1, 1, 3))
    with pytest.raises(ValueError, match="not complete"):
        aggregate_completed_session(**args, as_of=start + timedelta(hours=2))


def test_explicit_timezone_boundaries_handle_dst_offset_change() -> None:
    zone = ZoneInfo("America/New_York")
    # The caller supplies the correct local session boundary on the DST date.
    start = datetime(2026, 3, 8, 0, 0, tzinfo=zone)
    end = datetime(2026, 3, 8, 4, 0, tzinfo=zone)
    bars = [
        Candle("EURUSD", "1h", datetime(2026, 3, 8, 0, 0, tzinfo=zone),
               datetime(2026, 3, 8, 1, 0, tzinfo=zone), 1.1, 1.2, 1.0, 1.15, 1),
        Candle("EURUSD", "1h", datetime(2026, 3, 8, 1, 0, tzinfo=zone),
               datetime(2026, 3, 8, 3, 0, tzinfo=zone), 1.15, 1.2, 1.1, 1.16, 1),
        Candle("EURUSD", "1h", datetime(2026, 3, 8, 3, 0, tzinfo=zone),
               datetime(2026, 3, 8, 4, 0, tzinfo=zone), 1.16, 1.2, 1.1, 1.17, 1),
    ]
    result = aggregate_completed_session(
        bars,
        session_open=start,
        session_close=end,
        as_of=end,
        target_timeframe="session",
        expected_source_interval=timedelta(hours=1),
    )
    assert result.closed_at == end
    assert result.volume == 3



def test_completed_session_can_feed_causal_pivot_calculation() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    session = aggregate_completed_session(
        session_bars(start),
        session_open=start,
        session_close=start + timedelta(hours=3),
        as_of=start + timedelta(hours=3),
        target_timeframe="1d",
        expected_source_interval=timedelta(hours=1),
    )
    levels = calculate_pivot_levels(
        session,
        as_of=start + timedelta(days=1),
    )
    assert levels.source_timeframe == "1d"
    assert levels.source_closed_at == start + timedelta(hours=3)
    assert levels.pp == pytest.approx((103 + 99 + 103) / 3)



def test_aggregates_completed_daily_sessions_into_week_with_market_gaps() -> None:
    monday = datetime(2026, 1, 5, tzinfo=UTC)
    daily = []
    windows = []
    for index in range(5):
        opened = monday + timedelta(days=index)
        closed = opened + timedelta(days=1)
        daily.append(Candle(
            "EURUSD", "1d", opened, closed,
            1.10 + index / 100, 1.20 + index / 100,
            1.00 + index / 100, 1.15 + index / 100, 10,
        ))
        windows.append((opened, closed))
    result = aggregate_completed_period(
        daily,
        expected_sessions=windows,
        period_open=windows[0][0],
        period_close=windows[-1][1],
        as_of=windows[-1][1],
        target_timeframe="1w",
    )
    assert result.open == pytest.approx(1.10)
    assert result.high == pytest.approx(1.24)
    assert result.low == pytest.approx(1.00)
    assert result.close == pytest.approx(1.19)
    assert result.volume == 50


def test_weekly_aggregation_rejects_missing_daily_session() -> None:
    monday = datetime(2026, 1, 5, tzinfo=UTC)
    windows = [
        (monday + timedelta(days=index), monday + timedelta(days=index + 1))
        for index in range(5)
    ]
    daily = [
        Candle("EURUSD", "1d", opened, closed, 1.1, 1.2, 1.0, 1.15, 10)
        for opened, closed in windows[:4]
    ]
    with pytest.raises(ValueError, match="one completed candle"):
        aggregate_completed_period(
            daily,
            expected_sessions=windows,
            period_open=windows[0][0],
            period_close=windows[-1][1],
            as_of=windows[-1][1],
            target_timeframe="1w",
        )


def test_weekly_aggregation_rejects_period_not_yet_closed() -> None:
    monday = datetime(2026, 1, 5, tzinfo=UTC)
    windows = [
        (monday + timedelta(days=index), monday + timedelta(days=index + 1))
        for index in range(5)
    ]
    daily = [
        Candle("EURUSD", "1d", opened, closed, 1.1, 1.2, 1.0, 1.15, 10)
        for opened, closed in windows
    ]
    with pytest.raises(ValueError, match="not complete"):
        aggregate_completed_period(
            daily,
            expected_sessions=windows,
            period_open=windows[0][0],
            period_close=windows[-1][1],
            as_of=windows[-1][1] - timedelta(hours=1),
            target_timeframe="1w",
        )


def test_session_aggregation_rejects_out_of_order_and_mixed_series() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    bars = session_bars(start)
    with pytest.raises(ValueError, match="contiguously"):
        aggregate_completed_session(
            [bars[1], bars[0], bars[2]],
            session_open=start,
            session_close=start + timedelta(hours=3),
            as_of=start + timedelta(hours=3),
            target_timeframe="1d",
            expected_source_interval=timedelta(hours=1),
        )

    mixed_symbol = [bars[0], Candle(
        "ETHUSDT", "1h", bars[1].opened_at, bars[1].closed_at,
        100, 102, 99, 101, 2,
    ), bars[2]]
    with pytest.raises(ValueError, match="share symbol and timeframe"):
        aggregate_completed_session(
            mixed_symbol,
            session_open=start,
            session_close=start + timedelta(hours=3),
            as_of=start + timedelta(hours=3),
            target_timeframe="1d",
            expected_source_interval=timedelta(hours=1),
        )


def test_session_aggregation_rejects_negative_volume_and_non_finite_ohlc() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    negative_volume = [bar(start, volume=-1), *session_bars(start + timedelta(hours=1), 2)]
    with pytest.raises(ValueError, match="non-negative"):
        aggregate_completed_session(
            negative_volume,
            session_open=start,
            session_close=start + timedelta(hours=3),
            as_of=start + timedelta(hours=3),
            target_timeframe="1d",
            expected_source_interval=timedelta(hours=1),
        )

    bad_bar = Candle(
        "BTCUSDT", "1h", start, start + timedelta(hours=1),
        100, float("inf"), 99, 101, 2,
    )
    with pytest.raises(ValueError, match="finite"):
        aggregate_completed_session(
            [bad_bar, *session_bars(start + timedelta(hours=1), 2)],
            session_open=start,
            session_close=start + timedelta(hours=3),
            as_of=start + timedelta(hours=3),
            target_timeframe="1d",
            expected_source_interval=timedelta(hours=1),
        )


def test_period_aggregation_rejects_overlapping_expected_sessions() -> None:
    start = datetime(2026, 1, 5, tzinfo=UTC)
    windows = [
        (start, start + timedelta(days=1)),
        (start + timedelta(hours=12), start + timedelta(days=2)),
    ]
    candles = [
        Candle("EURUSD", "1d", opened, closed, 1.1, 1.2, 1.0, 1.15, 10)
        for opened, closed in windows
    ]
    with pytest.raises(ValueError, match="non-overlapping"):
        aggregate_completed_period(
            candles,
            expected_sessions=windows,
            period_open=start,
            period_close=start + timedelta(days=2),
            as_of=start + timedelta(days=2),
            target_timeframe="1w",
        )


def test_period_aggregation_rejects_mismatched_source_session() -> None:
    start = datetime(2026, 1, 5, tzinfo=UTC)
    windows = [(start, start + timedelta(days=1))]
    wrong = Candle(
        "EURUSD", "1d", start + timedelta(hours=1),
        start + timedelta(days=1, hours=1), 1.1, 1.2, 1.0, 1.15, 10,
    )
    with pytest.raises(ValueError, match="does not match"):
        aggregate_completed_period(
            [wrong],
            expected_sessions=windows,
            period_open=start,
            period_close=start + timedelta(days=1),
            as_of=start + timedelta(days=1),
            target_timeframe="1w",
        )


def test_session_aggregation_keeps_missing_volume_missing_and_sums_tick_counts():
    from dataclasses import replace

    start = datetime(2026, 1, 1, tzinfo=UTC)
    bars = [
        replace(candle, volume=None, tick_volume=7, volume_source="BiQuote")
        for candle in session_bars(start)
    ]
    result = aggregate_completed_session(
        bars, session_open=start, session_close=start + timedelta(hours=3),
        as_of=start + timedelta(hours=3), target_timeframe="session",
        expected_source_interval=timedelta(hours=1),
    )
    assert result.volume is None
    assert result.tick_volume == 21
    assert result.volume_source == "BiQuote"
