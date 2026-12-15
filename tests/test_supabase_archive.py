from __future__ import annotations

import json
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from silent_pattern_ai.supabase_archive import (
    SupabaseArchiveError,
    SupabaseArchiveReader,
)


def row(opened_at: str, *, volume=None, tick_volume=12, volume_source="TICK_COUNT"):
    opened = opened_at
    opened_dt = datetime.fromisoformat(opened_at)
    closed = (opened_dt + timedelta(minutes=5)).isoformat().replace("+00:00", "Z")
    observed = (opened_dt + timedelta(minutes=6)).isoformat().replace("+00:00", "Z")
    return {
        "idempotency_key": f"BiQuote|BTCUSD|5m|{opened}",
        "provider": "BiQuote",
        "feed": "BiQuote",
        "symbol": "BTCUSD",
        "timeframe": "5m",
        "opened_at": opened,
        "closed_at": closed,
        "observed_at": observed,
        "open": 100,
        "high": 105,
        "low": 99,
        "close": 103,
        "volume": volume,
        "tick_volume": tick_volume,
        "volume_source": volume_source,
        "close_evidence": "PROVIDER_ISOPEN_FALSE",
    }


class Response:
    def __init__(self, payload: object):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self):
        return self.payload


def reader_for(rows):
    captured = {}

    def opener(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return Response(rows)

    reader = SupabaseArchiveReader(
        "https://example.supabase.co",
        "sb_publishable_test",
        "user-jwt-test",
        opener=opener,
    )
    return reader, captured


def test_reads_only_confirmed_owner_scoped_series_and_sorts_chronologically():
    rows = [
        row("2026-12-15T20:10:00Z", volume=0, tick_volume=42, volume_source="PROVIDER_REPORTED"),
        row("2026-12-15T20:05:00Z"),
    ]
    reader, captured = reader_for(rows)
    candles = reader.fetch_closed_candles("btcusd", "5m", limit=250)

    request = captured["request"]
    query = parse_qs(urlparse(request.full_url).query)
    assert request.get_header("Apikey") == "sb_publishable_test"
    assert request.get_header("Authorization") == "Bearer user-jwt-test"
    assert query["symbol"] == ["eq.BTCUSD"]
    assert query["timeframe"] == ["eq.5m"]
    assert query["close_evidence"] == ["eq.PROVIDER_ISOPEN_FALSE"]
    assert query["order"] == ["opened_at.desc,idempotency_key.desc"]
    assert query["limit"] == ["250"]
    assert [item.candle.opened_at.minute for item in candles] == [5, 10]
    assert candles[1].candle.volume == 0
    assert candles[1].candle.tick_volume == 42
    assert candles[1].candle.volume_source == "PROVIDER_REPORTED"
    assert candles[0].candle.volume is None
    assert candles[0].candle.tick_volume == 12
    assert candles[0].provider == "BiQuote"
    assert candles[0].close_evidence == "PROVIDER_ISOPEN_FALSE"


def test_rejects_rows_without_explicit_close_evidence():
    invalid = row("2026-12-15T20:05:00Z")
    invalid["close_evidence"] = "UNKNOWN"
    reader, _ = reader_for([invalid])
    with pytest.raises(SupabaseArchiveError, match="explicit close evidence"):
        reader.fetch_closed_candles("BTCUSD", "5m")


def test_rejects_mixed_series_and_invalid_price_geometry():
    mixed = row("2026-12-15T20:05:00Z")
    mixed["symbol"] = "ETHUSD"
    reader, _ = reader_for([mixed])
    with pytest.raises(SupabaseArchiveError, match="another series"):
        reader.fetch_closed_candles("BTCUSD", "5m")

    malformed = row("2026-12-15T20:05:00Z")
    malformed["high"] = 98
    reader, _ = reader_for([malformed])
    with pytest.raises(SupabaseArchiveError, match="high/low geometry"):
        reader.fetch_closed_candles("BTCUSD", "5m")


def test_rejects_naive_timestamps_and_invalid_volume():
    malformed = row("2026-12-15T20:05:00Z")
    malformed["opened_at"] = "2026-12-15T20:05:00"
    reader, _ = reader_for([malformed])
    with pytest.raises(SupabaseArchiveError, match="timezone-aware"):
        reader.fetch_closed_candles("BTCUSD", "5m")

    malformed = row("2026-12-15T20:05:00Z")
    malformed["tick_volume"] = -1
    reader, _ = reader_for([malformed])
    with pytest.raises(SupabaseArchiveError, match="nonnegative"):
        reader.fetch_closed_candles("BTCUSD", "5m")


def test_requires_user_jwt_and_bounded_limit():
    with pytest.raises(ValueError, match="access token"):
        SupabaseArchiveReader("https://example.supabase.co", "publishable", "")
    reader, _ = reader_for([])
    with pytest.raises(ValueError, match="from 1 to 1000"):
        reader.fetch_closed_candles("BTCUSD", "5m", limit=1001)

def test_rejects_volume_values_that_conflict_with_their_provenance_label():
    malformed = row("2026-12-15T20:05:00Z", volume=None, tick_volume=12, volume_source="PROVIDER_REPORTED")
    reader, _ = reader_for([malformed])
    with pytest.raises(SupabaseArchiveError, match="no provider volume"):
        reader.fetch_closed_candles("BTCUSD", "5m")

    malformed = row("2026-12-15T20:05:00Z", volume=5, tick_volume=12, volume_source="UNAVAILABLE")
    reader, _ = reader_for([malformed])
    with pytest.raises(SupabaseArchiveError, match="must not contain volume values"):
        reader.fetch_closed_candles("BTCUSD", "5m")


def test_cursor_query_fetches_only_newer_candles_in_ascending_order():
    from datetime import UTC, datetime

    after = datetime(2026, 12, 15, 20, 5, tzinfo=UTC)
    reader, captured = reader_for([row("2026-12-15T20:10:00Z")])
    candles = reader.fetch_closed_candles("BTCUSD", "5m", after=after, limit=1000)

    query = parse_qs(urlparse(captured["request"].full_url).query)
    assert query["opened_at"] == ["gt.2026-12-15T20:05:00+00:00"]
    assert query["order"] == ["opened_at.asc,idempotency_key.asc"]
    assert len(candles) == 1
    assert candles[0].candle.opened_at == datetime(2026, 12, 15, 20, 10, tzinfo=UTC)


def test_cursor_must_be_timezone_aware():
    from datetime import datetime

    reader, _ = reader_for([])
    with pytest.raises(ValueError, match="timezone-aware"):
        reader.fetch_closed_candles("BTCUSD", "5m", after=datetime(2026, 12, 15, 20, 5))


def test_composite_cursor_includes_other_rows_at_the_same_open_time():
    from datetime import UTC, datetime

    after = datetime(2026, 12, 15, 20, 5, tzinfo=UTC)
    key = "BiQuote|BTCUSD|5m|2026-12-15T20:05:00Z"
    reader, captured = reader_for([row("2026-12-15T20:10:00Z")])
    reader.fetch_closed_candles(
        "BTCUSD", "5m", after=after, after_idempotency_key=key, limit=1000
    )

    query = parse_qs(urlparse(captured["request"].full_url).query)
    expected_filter = (
        "(opened_at.gt.2026-12-15T20:05:00+00:00,"
        "and(opened_at.eq.2026-12-15T20:05:00+00:00,"
        "idempotency_key.gt.BiQuote|BTCUSD|5m|2026-12-15T20:05:00Z))"
    )
    assert query["or"] == [expected_filter]
    assert query["order"] == ["opened_at.asc,idempotency_key.asc"]
