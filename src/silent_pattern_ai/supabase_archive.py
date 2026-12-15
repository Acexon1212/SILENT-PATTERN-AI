"""Read closed, owner-scoped candle history from the SILENT CORE Supabase archive.

This adapter uses the Supabase REST Data API with a publishable key and the
authenticated user's access token. Row-level security, not a caller-supplied
owner filter, determines which account's rows are visible.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from silent_pattern_ai.models import Candle


class SupabaseArchiveError(RuntimeError):
    """Raised when the authenticated candle archive cannot be read safely."""


@dataclass(frozen=True, slots=True)
class ArchivedCandle:
    """A normalized closed candle plus its original archive provenance."""

    candle: Candle
    provider: str
    feed: str
    observed_at: datetime
    close_evidence: str
    idempotency_key: str


def _parse_timestamp(value: object, field: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise SupabaseArchiveError(f"Archive row has no valid {field} timestamp.")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise SupabaseArchiveError(f"Archive row has an invalid {field} timestamp.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise SupabaseArchiveError(f"Archive row {field} timestamp is not timezone-aware.")
    return parsed


def _optional_nonnegative_number(value: object, field: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SupabaseArchiveError(f"Archive row {field} must be numeric or NULL.")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise SupabaseArchiveError(f"Archive row {field} must be finite and nonnegative.")
    return number


def _row_to_archived_candle(row: object, symbol: str, timeframe: str) -> ArchivedCandle:
    if not isinstance(row, dict):
        raise SupabaseArchiveError("Archive response contains a non-object row.")
    if row.get("symbol") != symbol or row.get("timeframe") != timeframe:
        raise SupabaseArchiveError("Archive response contains a candle from another series.")
    if row.get("close_evidence") != "PROVIDER_ISOPEN_FALSE":
        raise SupabaseArchiveError("Archive response contains a candle without explicit close evidence.")

    opened_at = _parse_timestamp(row.get("opened_at"), "opened_at")
    closed_at = _parse_timestamp(row.get("closed_at"), "closed_at")
    observed_at = _parse_timestamp(row.get("observed_at"), "observed_at")
    if closed_at <= opened_at:
        raise SupabaseArchiveError("Archive candle close time must follow its open time.")

    prices: dict[str, float] = {}
    for field in ("open", "high", "low", "close"):
        value = row.get(field)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SupabaseArchiveError(f"Archive row {field} must be numeric.")
        number = float(value)
        if not math.isfinite(number) or number <= 0:
            raise SupabaseArchiveError(f"Archive row {field} must be finite and positive.")
        prices[field] = number

    if prices["high"] < max(prices["open"], prices["close"], prices["low"]):
        raise SupabaseArchiveError("Archive candle has inconsistent high/low geometry.")
    if prices["low"] > min(prices["open"], prices["close"], prices["high"]):
        raise SupabaseArchiveError("Archive candle has inconsistent low/high geometry.")

    volume = _optional_nonnegative_number(row.get("volume"), "volume")
    tick_volume = _optional_nonnegative_number(row.get("tick_volume"), "tick_volume")
    volume_source = row.get("volume_source")
    if volume_source not in {"PROVIDER_REPORTED", "TICK_COUNT", "UNAVAILABLE"}:
        raise SupabaseArchiveError("Archive row has an unknown volume source.")
    if volume_source == "PROVIDER_REPORTED" and volume is None:
        raise SupabaseArchiveError("Provider-reported volume source has no provider volume.")
    if volume_source == "TICK_COUNT" and tick_volume is None:
        raise SupabaseArchiveError("Tick-count volume source has no tick volume.")
    if volume_source == "UNAVAILABLE" and (volume is not None or tick_volume is not None):
        raise SupabaseArchiveError("Unavailable volume source must not contain volume values.")

    provider = row.get("provider")
    feed = row.get("feed")
    idempotency_key = row.get("idempotency_key")
    if not all(isinstance(value, str) and value for value in (provider, feed, idempotency_key)):
        raise SupabaseArchiveError("Archive row is missing provider provenance.")

    candle = Candle(
        symbol=symbol,
        timeframe=timeframe,
        opened_at=opened_at,
        closed_at=closed_at,
        open=prices["open"],
        high=prices["high"],
        low=prices["low"],
        close=prices["close"],
        volume=volume,
        tick_volume=tick_volume,
        volume_source=volume_source,
    )
    return ArchivedCandle(
        candle=candle,
        provider=provider,
        feed=feed,
        observed_at=observed_at,
        close_evidence="PROVIDER_ISOPEN_FALSE",
        idempotency_key=idempotency_key,
    )


class SupabaseArchiveReader:
    """Read recent confirmed candles using a user's Supabase JWT and RLS."""

    def __init__(
        self,
        project_url: str,
        publishable_key: str,
        access_token: str,
        *,
        timeout_seconds: float = 10.0,
        opener: Callable[..., object] = urlopen,
    ) -> None:
        self.project_url = project_url.rstrip("/")
        self.publishable_key = publishable_key.strip()
        self.access_token = access_token.strip()
        self.timeout_seconds = timeout_seconds
        self._opener = opener
        if not self.project_url.startswith("https://"):
            raise ValueError("Supabase project URL must use HTTPS.")
        if not self.publishable_key or not self.access_token:
            raise ValueError("A publishable key and authenticated user access token are required.")
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be finite and positive.")

    def fetch_closed_candles(
        self,
        symbol: str,
        timeframe: str,
        *,
        limit: int = 500,
        after: datetime | None = None,
        after_idempotency_key: str | None = None,
    ) -> list[ArchivedCandle]:
        normalized_symbol = symbol.strip().upper()
        normalized_timeframe = timeframe.strip().lower()
        if not normalized_symbol or not normalized_timeframe:
            raise ValueError("symbol and timeframe are required.")
        if normalized_timeframe not in {"1m", "5m", "15m", "30m", "1h", "4h", "1d"}:
            raise ValueError("timeframe is not supported by the SILENT CORE archive.")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer from 1 to 1000.")
        if after is not None and (after.tzinfo is None or after.utcoffset() is None):
            raise ValueError("after must be timezone-aware.")
        if after_idempotency_key is not None and after is None:
            raise ValueError("after_idempotency_key requires after.")
        if after_idempotency_key is not None and not after_idempotency_key:
            raise ValueError("after_idempotency_key must be non-empty.")

        filters = {
                "select": (
                    "idempotency_key,provider,feed,symbol,timeframe,opened_at,closed_at,"
                    "observed_at,open,high,low,close,volume,tick_volume,volume_source,close_evidence"
                ),
                "symbol": f"eq.{normalized_symbol}",
                "timeframe": f"eq.{normalized_timeframe}",
                "close_evidence": "eq.PROVIDER_ISOPEN_FALSE",
                "order": (
                    "opened_at.asc,idempotency_key.asc"
                    if after is not None
                    else "opened_at.desc,idempotency_key.desc"
                ),
                "limit": str(limit),
        }
        if after is not None:
            timestamp = after.isoformat()
            if after_idempotency_key is None:
                filters["opened_at"] = f"gt.{timestamp}"
            else:
                filters["or"] = (
                    f"(opened_at.gt.{timestamp},"
                    f"and(opened_at.eq.{timestamp},idempotency_key.gt.{after_idempotency_key}))"
                )
        query = urlencode(filters)
        request = Request(
            f"{self.project_url}/rest/v1/market_candles?{query}",
            headers={
                "apikey": self.publishable_key,
                "Authorization": f"Bearer {self.access_token}",
                "Accept": "application/json",
            },
            method="GET",
        )
        try:
            response = self._opener(request, timeout=self.timeout_seconds)
            with response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise SupabaseArchiveError(
                f"Supabase archive request failed with HTTP {exc.code}."
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise SupabaseArchiveError("Supabase archive request could not reach the server.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SupabaseArchiveError("Supabase archive returned invalid JSON.") from exc

        if not isinstance(payload, list):
            raise SupabaseArchiveError("Supabase archive response must be a list of rows.")
        candles = [
            _row_to_archived_candle(row, normalized_symbol, normalized_timeframe)
            for row in payload
        ]
        candles.sort(key=lambda item: (item.candle.opened_at, item.idempotency_key))
        return candles
