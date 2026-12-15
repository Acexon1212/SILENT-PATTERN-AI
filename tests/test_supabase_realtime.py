from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from silent_pattern_ai.models import Candle
from silent_pattern_ai.supabase_archive import ArchivedCandle
from silent_pattern_ai.supabase_realtime import (
    ArchiveDeliveryKind,
    SupabaseRealtimeArchiveWatcher,
)


def archived(minute: int) -> ArchivedCandle:
    opened = datetime(2026, 12, 15, 20, minute, tzinfo=UTC)
    closed = datetime(2026, 12, 15, 20, minute + 5, tzinfo=UTC)
    candle = Candle(
        symbol="BTCUSD",
        timeframe="5m",
        opened_at=opened,
        closed_at=closed,
        open=100,
        high=105,
        low=99,
        close=103,
        volume=None,
        tick_volume=12,
        volume_source="TICK_COUNT",
    )
    return ArchivedCandle(
        candle=candle,
        provider="BiQuote",
        feed="BiQuote",
        observed_at=closed,
        close_evidence="PROVIDER_ISOPEN_FALSE",
        idempotency_key=f"BiQuote|BTCUSD|5m|{opened.isoformat()}",
    )


class FakeReader:
    def __init__(self, *, initial_empty=False):
        self.calls = []
        self.initial_empty = initial_empty

    def fetch_closed_candles(
        self, symbol, timeframe, *, limit=500, after=None, after_idempotency_key=None
    ):
        self.calls.append((symbol, timeframe, limit, after, after_idempotency_key))
        if after is None:
            return [] if self.initial_empty else [archived(0)]
        if (
            after == datetime(1970, 1, 1, tzinfo=UTC)
            and after_idempotency_key == ""
            and self.initial_empty
        ):
            return [archived(0)]
        if (
            after == archived(0).candle.opened_at
            and after_idempotency_key == archived(0).idempotency_key
        ):
            return [archived(5)]
        return []


class FakeChannel:
    def __init__(self, topic, config):
        self.topic = topic
        self.config = config
        self.callback = None
        self.status_callback = None
        self.event_name = None
        self.unsubscribed = False

    def on_broadcast(self, event, callback):
        self.event_name = event
        self.callback = callback
        return self

    async def subscribe(self, callback=None):
        self.status_callback = callback
        if callback is not None:
            callback("SUBSCRIBED", None)
        return self

    async def unsubscribe(self):
        self.unsubscribed = True


class FakeRealtime:
    def __init__(self):
        self.tokens = []

    def set_auth(self, token):
        self.tokens.append(token)


class FakeClient:
    def __init__(self, channel):
        self.realtime = FakeRealtime()
        self._channel = channel
        self.closed = False

    def channel(self, topic, config):
        self._channel.topic = topic
        self._channel.config = config
        return self._channel

    async def aclose(self):
        self.closed = True


def test_private_realtime_hint_triggers_incremental_archive_recovery():
    async def scenario():
        stop = asyncio.Event()
        reader = FakeReader()
        channel = FakeChannel("", {})
        client = FakeClient(channel)
        delivered = []

        async def token_provider():
            return "fresh-user-jwt"

        def handler(delivery):
            delivered.append(delivery)
            if delivery.kind == ArchiveDeliveryKind.INITIAL_SNAPSHOT:
                asyncio.get_running_loop().call_soon(channel.callback, {"payload": {}})
            else:
                stop.set()

        async def client_factory(_url, _key):
            return client

        watcher = SupabaseRealtimeArchiveWatcher(
            project_url="https://example.supabase.co",
            publishable_key="sb_publishable_test",
            user_id="verified-user-id",
            token_provider=token_provider,
            reader_factory=lambda _token: reader,
            client_factory=client_factory,
        )
        await watcher.watch("BTCUSD", "5m", handler, stop, poll_interval=5)

        assert channel.topic == "user:verified-user-id:market-candles"
        assert channel.config == {"config": {"private": True}}
        assert channel.event_name == "candles_archived"
        assert channel.unsubscribed is True
        assert client.closed is True
        assert client.realtime.tokens == ["fresh-user-jwt", "fresh-user-jwt"]
        assert len(delivered) == 2
        assert delivered[0].kind == ArchiveDeliveryKind.INITIAL_SNAPSHOT
        assert delivered[1].kind == ArchiveDeliveryKind.INCREMENTAL
        assert delivered[0].candles[0].candle.opened_at == archived(0).candle.opened_at
        assert delivered[1].candles[0].candle.opened_at == archived(5).candle.opened_at
        assert reader.calls[0][2:] == (500, None, None)
        assert reader.calls[1][2:] == (
            1000,
            archived(0).candle.opened_at,
            archived(0).idempotency_key,
        )

    asyncio.run(scenario())


def test_requires_verified_user_id_and_valid_poll_interval():
    async def token_provider():
        return "token"

    reader = FakeReader()
    try:
        SupabaseRealtimeArchiveWatcher(
            project_url="https://example.supabase.co",
            publishable_key="key",
            user_id="",
            token_provider=token_provider,
            reader_factory=lambda _token: reader,
        )
    except ValueError as exc:
        assert "verified authenticated user ID" in str(exc)
    else:
        raise AssertionError("Expected empty user ID to be rejected")


def test_reconnect_resumes_from_last_delivered_candle_cursor():
    async def scenario():
        stop = asyncio.Event()
        reader = FakeReader()
        first_channel = FakeChannel("", {})
        second_channel = FakeChannel("", {})
        first_client = FakeClient(first_channel)
        second_client = FakeClient(second_channel)
        clients = [first_client, second_client]
        delivered = []
        token_calls = 0

        async def token_provider():
            nonlocal token_calls
            token_calls += 1
            return f"fresh-user-jwt-{token_calls}"

        def handler(delivery):
            delivered.append(delivery)
            if delivery.kind == ArchiveDeliveryKind.INITIAL_SNAPSHOT:
                first_channel.status_callback("CHANNEL_ERROR", "simulated disconnect")
            else:
                stop.set()

        async def client_factory(_url, _key):
            return clients.pop(0)

        watcher = SupabaseRealtimeArchiveWatcher(
            project_url="https://example.supabase.co",
            publishable_key="sb_publishable_test",
            user_id="verified-user-id",
            token_provider=token_provider,
            reader_factory=lambda _token: reader,
            client_factory=client_factory,
        )
        await watcher.watch(
            "BTCUSD",
            "5m",
            handler,
            stop,
            poll_interval=5,
            initial_backoff=0.01,
            maximum_backoff=0.02,
        )

        assert len(delivered) == 2
        assert delivered[0].kind == ArchiveDeliveryKind.INITIAL_SNAPSHOT
        assert delivered[1].kind == ArchiveDeliveryKind.INCREMENTAL
        assert delivered[0].candles[0].candle.opened_at == archived(0).candle.opened_at
        assert delivered[1].candles[0].candle.opened_at == archived(5).candle.opened_at
        assert first_channel.unsubscribed and second_channel.unsubscribed
        assert first_client.closed and second_client.closed
        assert token_calls == 2
        assert reader.calls[1][3:] == (
            archived(0).candle.opened_at,
            archived(0).idempotency_key,
        )

    asyncio.run(scenario())


def test_empty_initial_archive_does_not_misclassify_first_live_candle_as_seed():
    async def scenario():
        stop = asyncio.Event()
        reader = FakeReader(initial_empty=True)
        channel = FakeChannel("", {})
        client = FakeClient(channel)
        delivered = []

        async def token_provider():
            return "fresh-user-jwt"

        def handler(delivery):
            delivered.append(delivery)
            if delivery.kind == ArchiveDeliveryKind.INITIAL_SNAPSHOT:
                asyncio.get_running_loop().call_soon(channel.callback, {"payload": {}})
            else:
                stop.set()

        async def client_factory(_url, _key):
            return client

        watcher = SupabaseRealtimeArchiveWatcher(
            project_url="https://example.supabase.co",
            publishable_key="sb_publishable_test",
            user_id="verified-user-id",
            token_provider=token_provider,
            reader_factory=lambda _token: reader,
            client_factory=client_factory,
        )
        await watcher.watch("BTCUSD", "5m", handler, stop, poll_interval=5)

        assert delivered[0].kind == ArchiveDeliveryKind.INITIAL_SNAPSHOT
        assert delivered[0].candles == ()
        assert delivered[1].kind == ArchiveDeliveryKind.INCREMENTAL
        assert delivered[1].candles[0].candle.opened_at == archived(0).candle.opened_at
        assert reader.calls[1][3:] == (datetime(1970, 1, 1, tzinfo=UTC), "")

    asyncio.run(scenario())
