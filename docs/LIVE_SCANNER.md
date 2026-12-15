# Live pattern scanner

The live scanner consumes `ArchiveDelivery` objects from
`SupabaseRealtimeArchiveWatcher`. It is read-only and evaluates only new
provider-confirmed closed candles.

## Important warm-start rule

The watcher distinguishes two delivery types:

- `INITIAL_SNAPSHOT`: the latest archived history is loaded into memory only.
  Detectors do **not** run on this snapshot, so old patterns are not presented
  as fresh live signals when the process starts.
- `INCREMENTAL`: rows archived after the initial snapshot are processed
  chronologically and passed to the registered detectors.

If the archive is empty at startup, the watcher establishes an empty warm start
and later archived candles are still delivered as incremental events.

## Usage

```python
from silent_pattern_ai.candlestick import CandlestickPatternDetector
from silent_pattern_ai.live_scanner import LivePatternScanner
from silent_pattern_ai.registry import DetectorRegistry
from silent_pattern_ai.supabase_realtime import (
    ArchiveDeliveryKind,
    SupabaseRealtimeArchiveWatcher,
)

registry = DetectorRegistry()
registry.register(CandlestickPatternDetector())
scanner = LivePatternScanner(registry, max_history=500)


def on_archive_delivery(delivery):
    results = scanner.handle_delivery(delivery)
    for result in results:
        print(
            result.status,
            result.symbol,
            result.timeframe,
            result.as_of,
            result.evidence,
            result.detector_issues,
        )


# Pass on_archive_delivery as the watcher's on_candles callback.
```

The watcher callback receives an `ArchiveDelivery` with `kind`, `symbol`,
`timeframe` and a tuple of archived candles. A callback may be synchronous or
asynchronous.

## Scanner safeguards

- Rejects rows without `PROVIDER_ISOPEN_FALSE` close evidence.
- Requires timezone-aware open, close and observation timestamps; the
  observation timestamp cannot precede the candle close.
- Validates OHLC geometry, positive finite prices and optional nonnegative
  volume/tick-volume.
- Keeps one bounded chronological history per symbol/timeframe.
- Ignores duplicate idempotency keys and identical repeated bars.
- Rejects conflicting same-time candles, out-of-order bars and overlapping bars.
- Resets a series and returns WAIT if its provider/feed source changes; sources
  are never silently mixed.
- Isolates detector failures. A failing detector produces a PARTIAL result and
  does not prevent other registered detectors from running.
- Validates detector ID/version, symbol/timeframe, status and evidence timestamp
  before publishing a pattern.
- Emits each newly observed evidence item once. Evidence already available at
  the warm-start cutoff is not emitted as a new live signal.

## Result statuses

| Status | Meaning |
|---|---|
| SEEDED | Warm-start context loaded; no detector was run |
| READY | All registered detectors completed successfully |
| PARTIAL | At least one detector failed or returned invalid evidence |
| WAIT | No detector is registered or the source changed and history was reset |
| DUPLICATE | Duplicate candle delivery ignored |

## What it does not claim

- No artificial or historical performance score.
- No win probability, accuracy, profitability or confidence percentage.
- No synthetic market data as evidence of detector quality.
- No entry, stop-loss, take-profit or position sizing generation.
- No ranking score until ranking rules are independently validated.
- No broker connection or order execution.

This is a live detector orchestration layer, not strategy backtesting and not
genuine-market validation. Detector replay and independent market evaluation
remain separate research tasks.
