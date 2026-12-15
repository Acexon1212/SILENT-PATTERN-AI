# SILENT CORE Supabase archive reader

The archive reader is a read-only consumer for the authenticated candle history written by SILENT CORE.

## Usage

```python
from silent_pattern_ai.supabase_archive import SupabaseArchiveReader

reader = SupabaseArchiveReader(
    project_url="https://<project-ref>.supabase.co",
    publishable_key="<sb_publishable_...>",
    access_token="<authenticated-user-access-token>",
)

archived = reader.fetch_closed_candles("BTCUSD", "5m", limit=500)
candles = [item.candle for item in archived]
```

Pass the publishable key and the current signed-in user's access token. Never pass a service-role key. The access token is verified by Supabase; RLS determines which owner's rows are visible. Do not persist the user token in source code or repository files.

The reader:
- Requests only one symbol/timeframe and explicit `PROVIDER_ISOPEN_FALSE` close evidence.
- Returns candles in chronological order even though the API query retrieves newest rows first.
- Preserves nullable provider volume and separate tick count.
- Retains provider, feed, observed-at, close-evidence and idempotency provenance in `ArchivedCandle`.
- Rejects mixed series, malformed timestamps, invalid OHLC geometry, invalid volume and unsupported timeframes.
- Uses the Python standard library; it adds no runtime dependency and performs no strategy backtest.

## Current limitation

This is a durable-history REST reader, not a private Realtime subscriber. The SILENT CORE client already writes compact private Broadcast notices; a later worker/UI integration must subscribe with the same authenticated user, fetch the durable rows after each notice, and run gap/reconnect recovery. Until then, callers can poll `fetch_closed_candles` for updates.
