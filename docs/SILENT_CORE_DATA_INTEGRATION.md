# SILENT CORE Live Market Data Integration

## Decision

SILENT CORE is the primary live market chart and market-data source for SILENT-PATTERN-AI. SILENT-PATTERN-AI is the analysis and research layer. Do not silently replace SILENT CORE's live feed with yfinance or another historical-download provider.

## Responsibility boundary

### SILENT CORE
- Owns the live market chart and its connected provider/feed integrations.
- Supplies instrument identity, timeframe, OHLCV candle values, timestamps, candle closure/finality, provider/source identity and feed health where available.
- Remains the user-facing chart/terminal unless a later approved change says otherwise.

### SILENT-PATTERN-AI
- Consumes a normalized stream or read-only API from SILENT CORE.
- Runs pattern detectors, technical/institutional context, evidence ranking and explanations.
- Stores timestamped candle snapshots/events for reproducible detector verification and optional strategy research.
- Does not place orders or connect to a broker for execution.

## Required integration contract

The actual SILENT CORE transport/API has not yet been inspected or confirmed. Do not invent an endpoint, websocket URL, database table, key or credential. First inspect the SILENT CORE repository and identify the supported feed boundary. Prefer a documented read-only interface or shared normalized event contract.

Each candle event should carry:
- provider and source identifier;
- canonical symbol/instrument identifier and market type;
- timeframe;
- open and close timestamps with timezone;
- OHLCV values;
- final/closed flag (or an equivalent explicit closure event);
- received-at timestamp and sequence/version where available.

Reject or quarantine malformed candles, duplicates, out-of-order events, mixed instruments/timeframes and unclosed candles for confirmed signals. Keep forming-candle updates provisional. A detector must never mark a pattern CONFIRMED using a candle that is not closed.

## Three separate operating paths

1. **Live analysis:** process incoming SILENT CORE candles. Display provisional developing patterns during a forming candle and confirm only after closure.
2. **Detector replay:** replay stored SILENT CORE candle snapshots in chronological order, with each evaluation seeing only data available at that historical time. This checks causality and detector behaviour; it does not simulate trades.
3. **Strategy backtesting:** separately simulate strategy rules against a historical candle archive sourced from SILENT CORE (or an explicitly approved equivalent if the archive lacks coverage). Apply next-bar execution, portfolio accounting and costs. Never call this live performance.

## Data persistence and coverage

For reliable replay and strategy research, SILENT CORE must expose or allow retention of a historical candle archive. A live chart alone is not a historical dataset. Record provenance and integrity metadata for each stored series. If retention/API access is unavailable, report the missing coverage instead of pretending it exists.

## Security and reliability

- Read-only integration; no trading permissions.
- Never commit API keys, tokens or private credentials.
- Support reconnects, heartbeat/staleness indicators and gap detection.
- Preserve provider outages and missing bars as explicit data-quality states.
- Do not forward-fill OHLCV bars to fabricate market activity.
- Keep the original source timestamps; do not relabel server receipt time as candle close time.

## Acceptance criteria

- SILENT CORE source/API contract is inspected and documented before implementation.
- A read-only adapter can consume a sample candle stream from the actual supported interface.
- Unit tests cover closed versus forming candles, duplicates, gaps, ordering, reconnects, invalid OHLCV and symbol/timeframe isolation.
- Live analysis and stored historical replay use the same normalized candle model.
- Strategy backtesting consumes stored candles through a separate historical interface and is not coupled to live signal execution.
- No unsupported claims about real-time feed coverage or historical completeness.
