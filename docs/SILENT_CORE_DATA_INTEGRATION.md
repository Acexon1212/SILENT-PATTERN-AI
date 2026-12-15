# SILENT CORE Live Market Data Integration

## Decision

SILENT CORE is the primary live market chart and market-data source for SILENT-PATTERN-AI. SILENT-PATTERN-AI is the analysis and research layer. Do not silently replace SILENT CORE's live feed with yfinance or another historical-download provider.

## Verified SILENT CORE repository facts

Inspected the public `Acexon1212/SILENT-CORE-` repository's README, application entry point, feed adapter and research backtest module.

- Frontend: React + TypeScript + Vite; chart: OpenAlgo Charts 2.7.5.
- Configured market-data provider: BiQuote REST + SignalR. README describes BiQuote as the sole configured provider for supported instruments.
- The feed adapter exposes historical bars, closed bars, live candle subscriptions, quote subscriptions and feed status.
- SILENT CORE stores provider-scoped candles in browser IndexedDB, capped at 12,000 bars per series. The app README says the provider's rolling REST history can be extended as candles are collected.
- The chart uses provider OHLC bars. The candle mapper currently returns time and OHLC values; its shown Bar shape does not include volume.
- The app has a Research Lab with an EMA crossover simulator, chronological development/validation/test segments, three sequential rolling slices, next-bar-open fills, and fee/spread/slippage assumptions. It is long-only and unleveraged, with limitations explicitly listed in its source.
- SILENT CORE is read-only and has no broker execution path.

These are source-code observations, not a live-network verification. The README itself says live API reachability and Android/mobile-network behaviour still require physical-device validation.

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

The SILENT CORE feed implementation has been inspected, but it is a browser-side TypeScript class and browser IndexedDB cache, not a published cross-application API. Its private BiQuote connection should not be duplicated by SILENT-PATTERN-AI. Do not invent an endpoint, websocket URL, database table, key or credential. The next technical task is to expose a supported read-only export/bridge from SILENT CORE, or a deliberate shared backend interface, and then consume that contract from SILENT-PATTERN-AI.

Each candle event should carry:
- provider and source identifier;
- canonical symbol/instrument identifier and market type;
- timeframe;
- open and close timestamps with timezone;
- OHLCV values;
- final/closed flag (or an equivalent explicit closure event);
- received-at timestamp and sequence/version where available.

Reject or quarantine malformed candles, duplicates, out-of-order events, mixed instruments/timeframes and unclosed candles for confirmed signals. Keep forming-candle updates provisional. A detector must never mark a pattern CONFIRMED using a candle that is not closed.

## Existing SILENT CORE Research Lab

SILENT CORE already contains a limited EMA-crossover backtesting implementation in `src/research/backtest.ts`. It uses next-bar-open fills, simple fixed fees/spread/slippage, a long-only unleveraged position model, chronological 60/20/20 splits and three fixed-rule rolling slices. It is not yet a general strategy plug-in engine and does not include funding/borrow, partial fills, market impact or broad statistical robustness testing.

SILENT-PATTERN-AI should not unknowingly duplicate this work. First decide whether to:
- reuse/extend SILENT CORE's existing research engine behind a shared normalized candle contract; or
- build a separate general strategy engine in SILENT-PATTERN-AI and keep the SILENT CORE Research Lab as its existing limited research feature.

Any expansion must be tested and documented; do not claim the existing EMA module is a complete institutional-grade backtester.

## Three separate operating paths

1. **Live analysis:** process incoming SILENT CORE candles. Display provisional developing patterns during a forming candle and confirm only after closure.
2. **Detector replay:** replay stored SILENT CORE candle snapshots in chronological order, with each evaluation seeing only data available at that historical time. This checks causality and detector behaviour; it does not simulate trades.
3. **Strategy backtesting:** separately simulate strategy rules against a historical candle archive sourced from SILENT CORE (or an explicitly approved equivalent if the archive lacks coverage). Apply next-bar execution, portfolio accounting and costs. Never call this live performance.

## Data persistence and coverage

SILENT CORE currently has a browser IndexedDB candle cache. That cache is scoped to the SILENT CORE browser origin and device; another GitHub Pages app origin cannot directly read it. For reliable replay and strategy research, expose a deliberate export/read-only API or shared backend archive, with explicit permission and data-provider terms compliance. A live chart alone is not a portable historical dataset. Record provenance and integrity metadata for each stored series. If retention/API access is unavailable, report the missing coverage instead of pretending it exists.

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


## Follow-up source and shared-backend inspection

A second source pass confirmed the following details:

- `src/research/analysis-bridge.ts` is not a market-data bridge. It only attaches a completed EMA research result to Live Analysis when the active symbol and interval match.
- `MultiProviderFeed` exposes `getBars`, `getClosedBars`, `subscribeBars`, `subscribeQuote` and feed-status subscriptions inside SILENT CORE. This is the correct source to adapt; do not create a second BiQuote connection in SILENT-PATTERN-AI.
- BiQuote's current candle mapper returns `time/open/high/low/close`; it does not map volume into the chart Bar. Volume must therefore be treated as unavailable by the bridge until the provider payload and mapper are explicitly extended and verified.
- The historical REST path filters rows whose `isOpen` field is true before returning closed bars. The realtime SignalR candle listener currently maps and forwards a candle without preserving an explicit final/closed flag. A live update must remain provisional unless closure is authoritatively established; the adapter must not infer confirmation from an unverified chart callback.
- The repository has no Supabase client dependency or Supabase application integration at present.

### Shared backend candidate checked

The connected Supabase project named `silent-core` is healthy. Its current public schema contains only the RLS-enabled `profiles` table; its migration history contains the profile/auth-trigger migration; and its only deployed Edge Function is `delete-account`. There is no candle archive table or market-feed bridge function yet.

Because the two GitHub Pages applications have different origins, their browser IndexedDB databases and BroadcastChannel namespaces are isolated. The technically viable shared-origin-independent route is a deliberately secured shared backend. Supabase is an available candidate, not yet an implemented or authorized data path.

### Recommended bridge shape

Subject to final implementation review:

1. Both applications use the same Supabase project and authenticated user identity. Never put a service-role or secret key in either browser application.
2. SILENT CORE adapts its existing `MultiProviderFeed`; it does not reconnect to BiQuote independently.
3. A durable candle table stores normalized, provenance-tagged candle snapshots with a uniqueness key across owner, provider, symbol, interval and candle-open timestamp. Closed candles are retained for replay; forming candles are not labelled confirmed.
4. A private Realtime Broadcast channel carries low-latency candle updates and feed-health changes. Authorization is enforced with RLS on `realtime.messages`; public unauthenticated channels are not the default.
5. SILENT-PATTERN-AI consumes the same normalized contract, loads recent closed candles from the archive, subscribes to live updates, and detects gaps/reconnects against persisted history.
6. Volume remains nullable/unknown until verified. Source close time, receipt time, provider identity and explicit closure evidence remain separate fields.

Before implementation, verify the current Supabase Realtime and API-key guidance. Add narrowly scoped RLS policies, test access using the real authenticated client roles, and confirm that no privileged key enters the frontend bundle. Do not create a public write policy just to make the bridge work.

### Bridge acceptance gates

- A real SILENT CORE feed event is published through the supported adapter.
- A separately loaded SILENT-PATTERN-AI client receives it across the two origins.
- Closed-candle status is established from provider evidence or an authoritative closed-bars read, not guessed from time alone.
- The same candle is persisted idempotently and can be fetched after reload.
- Private-channel and table access are denied to unauthenticated or unrelated users.
- No secret/service-role key is present in either static frontend.
- Volume is explicitly null/unavailable unless the actual source supplies it.


## Implementation update — 2026-12-15

The separate mobile-first web application is now published at https://acexon1212.github.io/SILENT-PATTERN-AI/.

The browser integration has been implemented against the existing SILENT CORE Supabase project and archive schema:

- Uses the public publishable key already used by SILENT CORE; no service-role or secret key is included.
- Requires a separate sign-in with the same Supabase user account used in SILENT CORE because GitHub Pages origins do not share browser sessions.
- Uses a distinct auth storage key for the Pattern AI origin.
- Reads only the signed-in owner's rows from `public.market_candles`; the existing RLS policy is the authorization boundary.
- Loads a recent archive index and up to 500 confirmed candles for a selected symbol/timeframe.
- Validates symbol, timeframe, explicit provider closure evidence and numeric OHLC values before rendering the archive chart.
- Subscribes to the matching private topic `user:<auth.uid>:market-candles`; a broadcast causes a fresh durable archive read rather than being treated as the candle itself.
- Shows provider/feed provenance, observation time and closure evidence in the chart inspector.
- Does not establish that a private broadcast has been received merely because the channel subscribes.

### Remaining runtime acceptance

The implementation is committed, but actual account-level verification is still required. Sign in from the published Pattern AI page using the same account as CORE, confirm that the user's candle archive appears, and then confirm a new closed-candle broadcast is received after CORE writes it. The app currently has no browser-facing detector execution service: the scanner, pattern overlays, step-through replay and research-run controls remain pending. The current chart is a verified closed-candle archive view, not a second live terminal.
