"""Private Supabase Realtime hints plus durable REST catch-up.

Realtime messages are hints only. The owner-scoped market_candles table remains
the source of truth, so reconnects and missed notifications are repaired by
cursor-based REST reads. The optional Supabase SDK is imported only when used.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import math
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from silent_pattern_ai.supabase_archive import ArchivedCandle, SupabaseArchiveReader


class ArchiveDeliveryKind(StrEnum):
    INITIAL_SNAPSHOT = "INITIAL_SNAPSHOT"
    INCREMENTAL = "INCREMENTAL"


@dataclass(frozen=True, slots=True)
class ArchiveDelivery:
    """Distinguish warm-start history from candles newly archived after startup."""

    kind: ArchiveDeliveryKind
    symbol: str
    timeframe: str
    candles: tuple[ArchivedCandle, ...]


TokenProvider = Callable[[], Awaitable[str]]
ReaderFactory = Callable[[str], SupabaseArchiveReader]
ClientFactory = Callable[[str, str], Awaitable[Any]]
CandleHandler = Callable[[ArchiveDelivery], object]
logger = logging.getLogger(__name__)


class SupabaseRealtimeError(RuntimeError):
    """Raised when the private Realtime watcher cannot be configured safely."""


async def _default_client_factory(project_url: str, publishable_key: str) -> Any:
    try:
        from supabase import acreate_client
    except ImportError as exc:
        raise SupabaseRealtimeError(
            "Install the optional 'realtime' extra to use Supabase Realtime."
        ) from exc
    return await acreate_client(project_url, publishable_key)


class SupabaseRealtimeArchiveWatcher:
    """Watch one authenticated user's private candle topic and repair missed rows."""

    def __init__(
        self,
        *,
        project_url: str,
        publishable_key: str,
        user_id: str,
        token_provider: TokenProvider,
        reader_factory: ReaderFactory,
        client_factory: ClientFactory = _default_client_factory,
    ) -> None:
        self.project_url = project_url.rstrip("/")
        self.publishable_key = publishable_key.strip()
        self.user_id = user_id.strip()
        self.token_provider = token_provider
        self.reader_factory = reader_factory
        self.client_factory = client_factory
        if not self.project_url.startswith("https://"):
            raise ValueError("Supabase project URL must use HTTPS.")
        if not self.publishable_key or not self.user_id:
            raise ValueError("A publishable key and verified authenticated user ID are required.")

    async def watch(
        self,
        symbol: str,
        timeframe: str,
        on_candles: CandleHandler,
        stop_event: asyncio.Event,
        *,
        poll_interval: float = 20.0,
        initial_backoff: float = 1.0,
        maximum_backoff: float = 30.0,
    ) -> None:
        """Run until stopped; reconnect and backfill from the last delivered candle."""
        normalized_symbol = symbol.strip().upper()
        normalized_timeframe = timeframe.strip().lower()
        if not normalized_symbol or not normalized_timeframe:
            raise ValueError("symbol and timeframe are required.")
        if not math.isfinite(poll_interval) or poll_interval <= 0:
            raise ValueError("poll_interval must be finite and positive.")
        if (
            not math.isfinite(initial_backoff)
            or not math.isfinite(maximum_backoff)
            or initial_backoff <= 0
            or maximum_backoff < initial_backoff
        ):
            raise ValueError("Reconnect backoff values must be finite, positive and ordered.")

        cursor: tuple[datetime, str] | None = None
        initial_snapshot_loaded = False
        backoff = initial_backoff
        topic = f"user:{self.user_id}:market-candles"

        while not stop_event.is_set():
            client = None
            channel = None
            try:
                access_token = await self._get_access_token()
                client = await self.client_factory(self.project_url, self.publishable_key)
                client.realtime.set_auth(access_token)

                wake = asyncio.Event()
                connection_lost = asyncio.Event()
                channel = client.channel(topic, {"config": {"private": True}})

                def on_broadcast(_payload: object, event: asyncio.Event = wake) -> None:
                    event.set()

                def on_subscribe(
                    status: object,
                    _error: object = None,
                    lost_event: asyncio.Event = connection_lost,
                    wake_event: asyncio.Event = wake,
                ) -> None:
                    normalized_status = str(getattr(status, "value", status)).upper()
                    if not normalized_status.endswith("SUBSCRIBED"):
                        lost_event.set()
                        wake_event.set()

                channel.on_broadcast("candles_archived", on_broadcast)
                await channel.subscribe(on_subscribe)

                cursor, initial_snapshot_loaded = await self._drain_archive(
                    normalized_symbol,
                    normalized_timeframe,
                    cursor,
                    initial_snapshot_loaded,
                    on_candles,
                    access_token,
                )
                backoff = initial_backoff

                while not stop_event.is_set():
                    try:
                        await asyncio.wait_for(wake.wait(), timeout=poll_interval)
                    except TimeoutError:
                        pass
                    wake.clear()
                    if stop_event.is_set():
                        break
                    if connection_lost.is_set():
                        raise SupabaseRealtimeError("Private Realtime channel disconnected.")

                    # Refresh the JWT before both Realtime and REST operations.
                    access_token = await self._get_access_token()
                    client.realtime.set_auth(access_token)
                    cursor, initial_snapshot_loaded = await self._drain_archive(
                        normalized_symbol,
                        normalized_timeframe,
                        cursor,
                        initial_snapshot_loaded,
                        on_candles,
                        access_token,
                    )
            except Exception:  # Reconnect boundary for SDK/network failures
                if stop_event.is_set():
                    break
                logger.exception("Realtime connection failed; retrying with archive recovery.")
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=backoff)
                except TimeoutError:
                    pass
                backoff = min(maximum_backoff, backoff * 2)
            finally:
                if channel is not None:
                    try:
                        await channel.unsubscribe()
                    except Exception:  # Cleanup must not mask reconnect
                        logger.warning("Realtime channel cleanup failed.", exc_info=True)
                if client is not None:
                    try:
                        await client.aclose()
                    except Exception:  # Cleanup must not mask reconnect
                        logger.warning("Supabase client cleanup failed.", exc_info=True)

    async def _get_access_token(self) -> str:
        token = await self.token_provider()
        if not isinstance(token, str) or not token.strip():
            raise SupabaseRealtimeError("The authenticated session has no current access token.")
        return token.strip()

    async def _drain_archive(
        self,
        symbol: str,
        timeframe: str,
        cursor: tuple[datetime, str] | None,
        initial_snapshot_loaded: bool,
        on_candles: CandleHandler,
        access_token: str,
    ) -> tuple[tuple[datetime, str] | None, bool]:
        """Seed a warm-start snapshot, then deliver every later archived page."""
        reader = self.reader_factory(access_token)
        if not initial_snapshot_loaded:
            batch = await asyncio.to_thread(
                reader.fetch_closed_candles, symbol, timeframe, limit=500
            )
            await self._deliver(
                on_candles,
                ArchiveDelivery(
                    ArchiveDeliveryKind.INITIAL_SNAPSHOT, symbol, timeframe, tuple(batch)
                )
            )
            cursor = (
                (batch[-1].candle.opened_at, batch[-1].idempotency_key)
                if batch
                else (datetime(1970, 1, 1, tzinfo=UTC), "")
            )
            initial_snapshot_loaded = True
            return cursor, initial_snapshot_loaded

        while True:
            batch = await asyncio.to_thread(
                reader.fetch_closed_candles,
                symbol,
                timeframe,
                limit=1000,
                after=cursor[0],
                after_idempotency_key=cursor[1],
            )
            if not batch:
                break
            await self._deliver(
                on_candles,
                ArchiveDelivery(
                    ArchiveDeliveryKind.INCREMENTAL, symbol, timeframe, tuple(batch)
                )
            )
            next_cursor = (batch[-1].candle.opened_at, batch[-1].idempotency_key)
            if next_cursor <= cursor:
                raise SupabaseRealtimeError("Archive cursor did not advance; refusing an infinite loop.")
            cursor = next_cursor
            if len(batch) < 1000:
                break
        return cursor, initial_snapshot_loaded

    @staticmethod
    async def _deliver(
        handler: CandleHandler,
        delivery: ArchiveDelivery,
    ) -> None:
        result = handler(delivery)
        if inspect.isawaitable(result):
            await result
