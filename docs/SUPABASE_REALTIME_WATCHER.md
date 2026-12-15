# SILENT CORE private Realtime consumer

SILENT-PATTERN-AI can listen to the authenticated user's private
`user:<user-id>:market-candles` Broadcast topic and reconcile every notice against
the durable `public.market_candles` archive.

## Install

```bash
pip install ".[realtime]"
```

The optional extra pins the official Supabase Python SDK to `2.34.2`.
The base pattern engine remains dependency-free.

## Watch one series

```python
import asyncio

from silent_pattern_ai.supabase_archive import SupabaseArchiveReader
from silent_pattern_ai.supabase_realtime import SupabaseRealtimeArchiveWatcher

PROJECT_URL = "https://<project-ref>.supabase.co"
PUBLISHABLE_KEY = "<sb_publishable_...>"


async def current_access_token() -> str:
    # Return a current JWT from your authenticated session manager.
    # Refresh it securely when required; do not hardcode or commit a JWT.
    ...


def reader_for_token(access_token: str) -> SupabaseArchiveReader:
    return SupabaseArchiveReader(
        PROJECT_URL,
        PUBLISHABLE_KEY,
        access_token,
    )


def on_candles(delivery):
    print("Delivery:", delivery.kind, delivery.symbol, delivery.timeframe)
    for item in delivery.candles:
        print(item.candle, item.provider, item.observed_at)


async def main(verified_user_id: str):
    stop = asyncio.Event()
    watcher = SupabaseRealtimeArchiveWatcher(
        project_url=PROJECT_URL,
        publishable_key=PUBLISHABLE_KEY,
        user_id=verified_user_id,
        token_provider=current_access_token,
        reader_factory=reader_for_token,
    )
    try:
        await watcher.watch("BTCUSD", "5m", on_candles, stop)
    finally:
        stop.set()


# verified_user_id must come from Supabase Auth get_user() for the same
# authenticated session used by current_access_token().
```

## Recovery behaviour

1. Join only the private topic belonging to the verified authenticated user.
2. Fetch the latest 500 confirmed candles from the durable REST archive.
3. Treat `candles_archived` Broadcast messages only as wake-up hints; never trust their payload as candle data.
4. Fetch rows after the composite `(opened_at, idempotency_key)` cursor, in ascending pages of up to 1,000 rows. This avoids skipping separate archive rows that share an identical candle-open timestamp.
5. Poll periodically even without a Broadcast, so missed notices and disconnected periods are repaired from the durable archive.
6. Reconnect with bounded exponential backoff and fetch forward from the last delivered cursor.
7. Refresh the access token through the caller-supplied token provider and update Realtime auth before each reconciliation.

The callback receives normalized `ArchivedCandle` objects, including original provider/feed labels, observed timestamp, close evidence and idempotency key. It can be synchronous or asynchronous.

## Security and limits

- Use a publishable key and the user's current JWT. Never use a service-role or secret key in this consumer.
- Obtain `verified_user_id` from Supabase Auth `get_user()`; do not trust user-editable metadata or a caller-entered account ID.
- The caller owns secure token refresh and must return the same user's current JWT.
- The Realtime topic is private and its access is enforced by the existing `realtime.messages` RLS policies. Supabase requires **Allow public access** to be disabled in Realtime settings for private-channel enforcement.
- Broadcast notices are hints. Durable archive rows are authoritative; missing rows cannot be reconstructed if SILENT CORE never archived them.
- Each watcher instance tracks one symbol/timeframe. Run one watcher per series or build a supervisor around it.
- A 500-candle initial snapshot is a bounded warm start, not a full-history export. Cursor catch-up retrieves every later archived row in pages.
- This module does not run detectors, generate trade plans, backtest strategies or place orders.


## Live detector orchestration

Use `delivery.kind` to distinguish the initial history snapshot from subsequent
newly archived candles. The scanner implementation and its warm-start rules are
documented in [LIVE_SCANNER.md](LIVE_SCANNER.md).
