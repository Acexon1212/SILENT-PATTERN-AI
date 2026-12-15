# Development checkpoints

| Checkpoint | Deliverable | Status |
|---|---|---|
| 1 | Register the research candidates | COMPLETE — 17 retained |
| 2 | Public-source and licence triage | COMPLETE — current snapshots screened; recheck before any later integration |
| 3 | Core package, shared models and repository documentation | COMPLETE |
| 4 | Feature inventory across all 17 repositories | COMPLETE — see REPOSITORY_FEATURE_AUDIT.md |
| 5 | Candle integrity, closed-bar and no-look-ahead test suite | FOUNDATION COMPLETE |
| 6 | Native engulfing detector and optional TA-Lib adapter | IMPLEMENTED — verify latest CI and runtime parity |
| 7 | Chronological detector replay | IMPLEMENTED — genuine-market dataset replay pending |
| 8 | Inspect SILENT CORE live-feed/API and define read-only integration | RESEARCH COMPLETE — bridge implementation pending |
| 9 | Normalize SILENT CORE candle events and persist traceable candle history | PARTIALLY VERIFIED — authenticated sign-in and 590 owner-scoped closed BiQuote candles observed; private watcher delivery and dashboard public-access setting still unverified |
| 10 | Strategy backtesting engine contract and execution semantics | IMPLEMENTED — CI verified; no historical strategy run performed |
| 11 | Minimal event-driven backtesting vertical slice | IMPLEMENTED — CI verified; fixture tests only |
| 12 | Cost-aware accounting, portfolio and risk metrics | IMPLEMENTED — CI verified; fixture tests only |
| 13 | Walk-forward, out-of-sample and robustness diagnostics | IMPLEMENTED — CI verified; no historical strategy run performed |
| 14 | Remaining detector families: classical, harmonic, SMC/ICT | IMPLEMENTED — Shark/Cypher added; broader market validation remains in checkpoint 17 |
| 15 | Unified evidence, confluence, ranking and level proposals | IN PROGRESS — independent-group confluence vertical slice implemented; numeric ranking and upstream price-proposal integration pending |
| 16 | Research application interface and reports | IN PROGRESS — deterministic JSON/Markdown report export slice added; interactive research UI remains pending |
| 17 | Genuine-market detector and strategy evaluation | PENDING — traceable SILENT CORE data required |
| 18 | Full regression, security, licence and documentation review | PENDING |

## Current detector work

The native two-candle body-engulfing recognizer remains the baseline. An optional TA-Lib `CDLENGULFING` adapter has also been added as a separate implementation. The adapter must pass its optional-dependency tests and parity checks before it is considered verified.

## Detector replay

The chronological replay harness exposes only candle prefixes available at each decision time. It is a detector-causality tool, not a trading simulation. Controlled unit tests do not establish real-market detection quality. Genuine market OHLCV replay remains pending.

## Newly authorised strategy research

Strategy profitability backtesting is now part of the project roadmap. It will be implemented as a separate, strategy-agnostic research subsystem, not mixed into detector replay.

The first backtesting milestone is the contract and semantics:
- point-in-time data access;
- strategy signal timing;
- next-bar execution and fill assumptions;
- order, portfolio, cash and position lifecycle;
- fees, spread and slippage;
- reproducible experiment metadata.

Then implement a minimal event-driven engine with tests. Walk-forward, untouched out-of-sample, bootstrap/permutation, Monte Carlo and overfitting diagnostics follow in later checkpoints.

No live broker connection or live order execution is included. Historical backtest results must be labelled simulated and conditional, and negative results must be retained.


## Bridge inspection update

Latest SILENT-PATTERN-AI verification: GitHub Actions run #40 completed successfully on commit `558a53eb25062e0a40ea546e4051719989bbc085`; test and lint steps both passed.

Follow-up SILENT CORE inspection confirms that its existing `analysis-bridge.ts` is research-context-only, not a live market-data bridge. The supported source adapter is `MultiProviderFeed`; its internal methods include historical bars, closed bars, live bar subscriptions and feed status. The current candle mapper does not expose volume, and the realtime SignalR listener does not preserve an explicit closed flag. These are bridge-contract issues that must be fixed before confirmed live detections can rely on the stream.

A connected healthy Supabase project named `silent-core` was inspected read-only. It currently has only an RLS-enabled `profiles` table and a `delete-account` Edge Function; no market candle archive or feed bridge exists. Supabase is therefore a candidate shared backend, not an existing integration. The recommended design is authenticated, private Realtime Broadcast for live updates plus an RLS-protected durable candle archive. No database schema or frontend integration has been changed yet.


## Pivot-point and trade-plan module (research added)

The original 16-candidate audit found no documented complete formula-based pivot-point implementation. Added candidate #17 QuanTAlib for technical evaluation (Python package, Apache-2.0, six documented pivot families). mtdata-mcp is a methodology reference only because it requires Windows/MT5 and contains live-order tools; Bipins.Trading is a C# secondary reference.

Before implementing this module, verify QuanTAlib's Python API and formula/period semantics. The planned analysis hierarchy is D1/4H bias, H1 trend/levels, 15M setup confirmation and 5M entry refinement; 2M/1M are optional only if the SILENT CORE feed supports them. A qualified plan must include Entry, TP1, TP2 and SL from actual structure and confluence, otherwise WAIT. See `docs/PIVOT_POINT_RESEARCH.md`.

This research is separate from the SILENT CORE live-data bridge. No pivot dependency or strategy logic has been integrated yet.


## Pivot module implementation update

Added `src/silent_pattern_ai/pivot_points.py` and `tests/test_pivot_points.py`:
- Native Classic, Fibonacci, Camarilla, Woodie and DeMark pivot formulas.
- Timezone-aware `as_of` guard rejects a source candle that has not closed.
- Source symbol/timeframe/open/close timestamps are retained in the result.
- Trade-plan geometry helper selects two valid targets and calculates risk/reward; it does not generate a trade signal or fabricate levels.

QuanTAlib's Python wrappers return only the central PP series for the audited pivot methods, while its C# classes expose full support/resistance outputs. It is therefore retained as a formula reference, not added as a runtime dependency. Formula implementation and tests are committed; GitHub Actions run #58 passed (54 tests; Ruff clean).

Completed-session aggregation is now implemented as an explicit caller-supplied session-window primitive. Instrument calendar definitions, MTF alignment, market-structure-derived entry/SL/TP candidates, and integration with actual SILENT CORE closed candles remain separate later checkpoints.


## Phase 3 — Candidate research and selection

**COMPLETE — source/feature/licence screening closed for the current 2026-12-15 public repository snapshots.** All 17 candidates are preserved in `CANDIDATE_REGISTER.md`; the detailed feature inventory remains in `REPOSITORY_FEATURE_AUDIT.md`. The register now distinguishes verified licences, restricted/reference-only sources, missing licence, unavailable repository and the one optional TA-Lib adapter. Completion means the candidate-screening decision is documented; it does not certify the correctness or profitability of candidate algorithms. No candidate was removed and no unapproved source was copied.

## Phase 4 — Pivot-point calculations and completed-session inputs

**COMPLETE — formula engine and completed daily/weekly period aggregation have automated CI coverage.** Supports Classic, Fibonacci, Camarilla, Woodie and DeMark levels; timezone-aware as-of guard; source provenance; trade-plan geometry helper; intraday-to-session aggregation; and daily-session-to-week aggregation with explicit market-closure gaps, missing-session checks and DST-safe UTC duration checks. See `PIVOT_POINT_RESEARCH.md`.

Phase 4 does not claim to provide instrument calendars, a SILENT CORE live-feed bridge, market-structure-derived entry/SL/TP, or MTF confluence. Those are later checkpoints. A caller must supply the instrument's correct timezone/session boundaries and expected weekly session windows; the library intentionally does not guess market calendars or holidays.


## Phase 3 and Phase 4 completion record — 2026-12-15

### Phase 3 — COMPLETE
- All 17 registered candidates remain preserved; none was removed.
- Rechecked current public repository snapshots and GitHub licence metadata.
- Read available root licence files and corrected the candidate register where repository metadata and licence files differ.
- TradingPatternScanner has no root LICENSE file in the inspected snapshot and GitHub reports `NOASSERTION`; do not assume reuse rights. Its published accuracy figures are based on synthetic data.
- Smart Money Concepts has no root licence file in the inspected snapshot; no code reuse without explicit permission.
- SMC Zones explicitly carries PolyForm Noncommercial 1.0.0.
- Chart Pattern Backtester remains unavailable (GitHub 404); it is retained but not represented as audited.
- All other accessible candidates' licence identifiers and commit snapshots are recorded in `CANDIDATE_REGISTER.md`.
- Feature inventory and final dispositions are recorded in `REPOSITORY_FEATURE_AUDIT.md`.
- Phase 3 completion means candidate discovery, feature inventory, source availability and licence screening are documented. It does not certify detector accuracy, profitability, or permission to copy code beyond each licence.

### Phase 4 — COMPLETE
- Native Classic, Fibonacci, Camarilla, Woodie and DeMark formulas.
- Explicit prior-completed-candle `as_of` guard and source-candle provenance.
- Completed session aggregation from contiguous, fully covered source bars.
- Completed larger-period aggregation from caller-specified completed sessions, allowing explicit market-closure gaps.
- UTC duration/continuity checks handle daylight-saving offset transitions.
- Invalid, partial, missing, duplicate, overlapping, out-of-order, mixed-series, non-finite and negative-volume inputs are rejected.
- Trade-plan geometry helper validates supplied entry/stop/target geometry only; it does not create signals or invent levels.
- Added independent non-symmetric formula fixtures, including DeMark bullish/bearish/equal branches, and expanded session-integrity edge-case tests.
- GitHub Actions run #85 passed: **72 tests passed** and **Ruff clean**.

The caller still owns the instrument-specific market calendar: correct crypto daily boundary, FX broker rollover, exchange session, holidays, timezone and expected weekly sessions must be supplied explicitly. Phase 4 does not implement those calendars, the SILENT CORE bridge, market-structure detectors, multi-timeframe confluence or live signals; those remain later checkpoints.


## Phase 5 — Market-structure detection (implementation in progress)

Added `src/silent_pattern_ai/market_structure.py` with causal, closed-candle implementations for:
- Confirmed swing highs and lows with configurable left/right confirmation delay.
- Close-based BOS and CHoCH labels.
- Relative-tolerance EQH/EQL clustering.
- Wick-through-and-close-back liquidity sweep evidence.
- Basic support/resistance clustering from confirmed swing points.
- Close-break trend/range/transition labels.
- ATR-normalized candle-body displacement.

Added `tests/test_market_structure.py` and `docs/MARKET_STRUCTURE_RESEARCH.md`.
Controlled unit tests verify mechanics and no-lookahead boundaries only; they are not
real-market performance evidence. The module does not generate entries, stops, targets,
probabilities, or trade recommendations. Phase 5 remains IN PROGRESS until CI passes
and the implementation receives a complete regression review.


## Phase 5 — Market-structure detection (COMPLETE)

The market-structure implementation and its controlled regression suite are committed. GitHub Actions run #92 succeeded on commit 6826bc66350f64128c0c73cb6de64d73682e2c02. The suite previously reported 82 passing tests and Ruff clean. This verifies implementation mechanics and causality fixtures, not real-market predictive accuracy or profitability.

## Phase 6 — Institutional pattern detection (IN PROGRESS)

First vertical slice committed:
- Fair Value Gaps: three-candle wick-gap detection; closed-third-candle confirmation; subsequent closed-candle touch/fill tracking.
- Order Blocks: bounded nearest-opposite-candle heuristic preceding a directional displacement candle; explicit ATR threshold; later mitigation/invalidation tracking.
- Shared validation rejects forming/future candles, mixed series, invalid OHLCV and non-chronological/overlapping input.
- Added independent tests and method/limitation documentation.

The definitions are intentionally explicit heuristics, not claims of a universal ICT/SMC definition. Controlled fixtures do not establish real-market effectiveness. Breaker blocks, mitigation blocks, premium/discount, liquidity pools, Fibonacci/harmonic patterns and volume-aware evidence remain pending. GitHub Actions run #99 succeeded on commit 1c73830e4db205d6b9d0d47c758054daf7693098: 90 tests passed and Ruff was clean. This closes the first vertical slice only; Phase 6 remains IN PROGRESS while the remaining detector families are implemented and reviewed.


### Phase 6 — second detector slice (committed; CI pending)
Added:
- Breaker-block candidates: a previously detected OB must first be invalidated by a closed candle, then revisited by a later closed candle.
- Mitigation-block candidates: explicitly defined as a retested, non-invalidated OB under this project's narrow research heuristic.
- Premium/discount dealing range: midpoint between latest confirmed swing high and swing low; returns no range without valid anchors.
- Liquidity-pool candidates: confirmed EQH/EQL clusters, with pivot timestamps and buy-side/sell-side labels.
- Independent tests and methodology documentation in `INSTITUTIONAL_ZONES_RESEARCH.md`.

These remain descriptive research labels. Equal highs/lows do not prove resting orders exist, and the mitigation-block rule is not a universal SMC/ICT definition. Controlled fixtures are not real-market effectiveness evidence. Phase 6 remains IN PROGRESS pending CI and remaining Fibonacci/harmonic/volume detector work.


### Phase 6 — third detector slice (CI verified)
Added native Fibonacci retracement levels and a strict Gartley XABCD detector using confirmed alternating pivots. The Gartley detector exposes its four measured ratios and waits until all five pivots are confirmed. Other harmonic families and volume-based confirmation remain pending.

GitHub Actions run #111 succeeded on commit `b13675618c03b996864a41a295cf37d35beae64b`: **99 tests passed** and **Ruff clean**. The tests use controlled fixtures; no genuine-market accuracy or profitability claim is made.


### Phase 6 — expanded harmonic families (CI pending)
The harmonic engine now includes Gartley, Bat, Butterfly and Crab ratio templates, with a shared configurable tolerance and confirmed-pivot-only evaluation. The original Gartley API remains available. Shark and Cypher remain pending.

Volume confirmation is deliberately deferred: the SILENT CORE candle mapper inspected earlier does not yet preserve a verified volume field or explicit realtime candle-finality flag. The detector must not treat missing or unverified volume as zero or infer institutional order flow from it.


## Phase 6 — institutional pattern implementation update (2026-12-15)

The remaining Shark and Cypher harmonic families are now implemented in the native confirmed-pivot engine. The two patterns use family-specific ratio sets; Cypher uses CD/XC rather than the other families' CD/BC measurement. Positive fixtures and future-pivot rejection tests were added.

Volume handling is now explicit rather than assumed:
- SILENT CORE's BiQuote adapter preserves provider-reported `volume`, separate `tickVolume`, and explicit `isOpen` finality when present.
- The chart's optional volume field is populated only from the provider's own `volume` field. Tick count remains a separate property and is never silently relabelled as traded quantity.
- Closed-history retrieval now requires `isOpen === false`; missing finality is not silently treated as closed.
- The IndexedDB cache preserves the additional candle metadata.
- SILENT-PATTERN-AI Candle accepts unavailable provider volume, carries tick volume and source separately, and has a non-directional relative activity detector with explicit measurement selection. Missing data and zero baselines remain unavailable.

Controlled tests cover both adapters, cache preservation, optional volume, separate tick-count activity, Shark/Cypher ratios and future-pivot guards. These tests establish implementation mechanics only. Live BiQuote payload verification, authenticated SILENT CORE-to-pattern-app history integration and genuine-market detector replay remain pending in checkpoints 8, 9 and 17. Do not claim market effectiveness or enable live volume confirmation for an instrument until its actual payload semantics have been verified.


## Phase 6 — institutional pattern detection (IMPLEMENTATION COMPLETE)

**Implementation and controlled regression are complete.** The engine now includes FVG, order-block heuristics, breaker and mitigation candidates, premium/discount, EQH/EQL liquidity pools, Fibonacci retracements, and six confirmed-pivot harmonic families: Gartley, Bat, Butterfly, Crab, Shark and Cypher. Volume activity evidence supports explicit provider-volume or tick-count selection and does not mix the two.

Verification:
- SILENT-PATTERN-AI GitHub Actions run #128 succeeded: **109 tests passed**, Ruff clean.
- SILENT CORE GitHub Actions run #358 succeeded: **73 tests passed**, TypeScript check and production build passed.
- Adapter tests confirm provider volume, tick volume and explicit finality are preserved independently and survive IndexedDB caching.

This closes the detector implementation phase, not live-market validation. The following remain explicit gates:
1. Live BiQuote/device payload verification for each instrument class.
2. Authenticated SILENT CORE-to-SILENT-PATTERN-AI bridge and durable closed-candle history (checkpoint 9).
3. Genuine-market detector replay and independent effectiveness evaluation (checkpoint 17).
4. Any market with no verified measurement must continue to show volume unavailable; tick volume must never be labelled traded volume.

## Next phase — Phase 7: Multi-timeframe analysis engine

Begin the causal MTF engine with D1, 4H, 1H, 15M and 5M. Each timeframe must carry its own source, coverage, latest closed timestamp and data-quality status. Align only completed candles; do not promote a forming higher-timeframe candle to confirmed evidence. Conflicts between timeframes should produce a neutral/WAIT state rather than forced confluence. 1M/2M are optional only where the live provider supplies reliable coverage.

Phase 7 must remain independent of strategy backtesting and must not generate entries, targets or stops until the later trade-plan checkpoint has sufficient evidence.


## Phase 7 — Multi-timeframe analysis engine (first slice implemented)

Added `src/silent_pattern_ai/multi_timeframe.py` and `tests/test_multi_timeframe.py`. The first slice independently analyzes D1, 4H, 1H, 15M and 5M closed-candle structure, records per-timeframe readiness/bias/latest close, derives the D1/4H/1H higher-timeframe bias, and returns WAIT for missing, short, neutral or conflicting evidence. 1M/2M remain opt-in only when reliable source coverage exists.

The engine does not assume a fixed stale-data threshold or instrument session calendar, and it does not create trade plans. See `docs/MULTI_TIMEFRAME_RESEARCH.md`. This slice remains subject to CI verification and will be expanded with source coverage, session alignment and richer pattern evidence.


### Phase 7 — five-state directional meter (implementation added; CI pending)

Added a weighted directional gauge to the multi-timeframe result: STRONG_SELL, SELL, NEUTRAL, BUY and STRONG_BUY. Scores range from -100 to +100; D1/4H/1H receive more weight than 15M/5M. The gauge may move as new closed-candle evidence arrives; it is not a probability or prediction. Coverage is reported separately, and missing/short frames keep overall readiness at WAIT even when the available evidence produces a directional label. Controlled tests now cover score, conflict and coverage. Provider provenance, session coverage, gap counts and freshness remain to be implemented with explicit caller-supplied calendars/metadata.


### Phase 7 — provenance, coverage and evidence integration (CI verified)

Added `src/silent_pattern_ai/coverage.py` with caller-supplied provider/feed provenance, expected candle cadence, maximum-age freshness checks, gap/overlap/future-candle detection, and optional explicit session-window alignment. No universal stale threshold or exchange calendar is inferred.

`analyze_multi_timeframe` now accepts per-timeframe coverage reports. STALE, INCOMPLETE, INVALID and MISSING data cannot count as READY directional evidence, so they force the overall result to WAIT. Provider, gap count, age, freshness and session alignment are exposed for each timeframe. Without a supplied coverage report, these fields remain UNASSESSED.

The MTF result also exposes confirmed institutional/harmonic pattern labels per timeframe. Only CONFIRMED, matching-symbol/timeframe evidence observed no later than `as_of` is included. Developing/future evidence is excluded. Pattern labels remain separate from the directional meter and do not create extra directional votes, avoiding double-counting.

Verification: GitHub Actions run #169 succeeded on commit `6d5c66fc77aec485d15bafee4b53338db65bdbac`: **125 tests passed** and Ruff reported **All checks passed**. This validates controlled implementation mechanics, not genuine-market predictive accuracy, live provider authentication or profitability.

Phase 7 is now materially expanded but remains separate from the SILENT CORE live bridge (checkpoint 9), independent detector replay on genuine archives (checkpoint 17), and trade-plan generation (checkpoint 15 workstream).

## Trade-plan generation — evidence-gated vertical slice (checkpoint 15 workstream)

Added `src/silent_pattern_ai/trade_plan.py` and `tests/test_trade_plan.py`. The generator requires fully ALIGNED multi-timeframe analysis and complete directional-meter coverage. It derives LONG/SHORT only from unanimous MTF bias and accepts entry, stop and target prices only as caller-supplied `PriceEvidence` with source identifiers, timestamps, explicit confirmation, matching market symbol and a timeframe identifier.

The generator validates that every supplied level is finite, positive, confirmed, observed no later than `as_of`, and belongs to the same symbol as the MTF analysis. It also rejects an invalid/naive analysis cutoff timestamp. It delegates geometric validation and nearest-two-target selection to the existing pivot-point trade-plan helper. A plan is QUALIFIED only when stop geometry is valid and two supplied targets meet the configured minimum reward/risk. Otherwise it returns WAIT with reasons and no fabricated prices.

Tests cover long and short plans, mixed/incomplete MTF rejection, insufficient reward/risk, unconfirmed/future price evidence and missing levels. This is a plan-assembly contract, not a live signal feed: actual confirmed entry/stop/target proposals must be supplied by upstream detectors and SILENT CORE integration. No position sizing, order placement, probability or profitability claim is included.


## Checkpoint 9 — SILENT CORE authenticated candle archive (partial implementation, 2026-12-15)

### SILENT CORE producer
- The candle quality normalizer now preserves optional provider `volume`, separate `tickVolume`, `volumeType` and explicit `isClosed` metadata. Missing values remain missing.
- The history fallback signature includes volume type, tick count and finality, so an unchanged OHLC bar is still emitted when its provider close flag changes.
- `src/feeds/candle-archive.ts` creates a normalized event only when BiQuote explicitly reports `isClosed === true` (mapped from `isOpen === false`). It records stable idempotency, OHLC, timestamps, nullable provider volume, separate tick count and source metadata.
- `MultiProviderFeed` exposes an optional batch archive sink for confirmed live bars and explicit closed-history requests.
- SILENT CORE uses the pinned `@supabase/supabase-js@2.120.0` client with PKCE email/password Auth, publishable key and a private per-user Realtime channel. No service-role key is present in the frontend.
- The account panel supports sign-in, account creation and sign-out. After sign-in it requests up to 500 explicitly closed candles for the selected symbol/timeframe and archives live closed-bar events.
- Supabase migrations `20261215194111` and `20261215194127` create the archive table, owner-scoped RLS policies and private Realtime message policies, then revoke default table grants from anon/authenticated and grant authenticated only SELECT/INSERT.
- Database checks confirm RLS is enabled, anon has no table privileges, authenticated has only SELECT/INSERT, and a transaction-level test can insert/read its own row while a different simulated user sees zero rows. Test rows were rolled back.
- SILENT CORE GitHub Actions run #396 passed: 84 tests, TypeScript check and production build. GitHub Pages deployment run #252 succeeded.

### SILENT-PATTERN-AI consumer
- Added `src/silent_pattern_ai/supabase_archive.py`, a standard-library REST reader requiring the publishable key plus a current authenticated user JWT.
- It queries only the requested symbol/timeframe and explicit close evidence, maps rows to the existing `Candle` model, preserves provider/feed/observed-at/idempotency provenance, sorts chronologically and rejects malformed data.
- Added controlled unit tests. GitHub Actions run #197 passed: 138 tests and Ruff clean. These validate reader mechanics only, not market performance.

### Remaining acceptance work
- In Supabase Dashboard, set the GitHub Pages site URL and redirect allowlist documented in `SILENT-CORE-/docs/SUPABASE_SETUP.md`.
- Disable **Realtime → Allow public access** before relying on private-channel isolation. The dashboard setting is not readable/writable through the connected project tools, so it remains a manual verification item.
- Enable leaked-password protection; the current Supabase security scan reports it disabled.
- Complete an actual sign-up/confirmation/sign-in on the deployed app, verify a candle is persisted through the browser client, and verify a second account cannot read it.
- Add a private Realtime subscriber in the SILENT-PATTERN-AI consumer, then implement reconnect/gap recovery from the durable archive.
- Verify live BiQuote close-flag and volume semantics on real supported instruments. Caller-provided provider metadata is provenance, not cryptographic proof.
- Do not claim complete live integration or market effectiveness until these checks pass.

The archive is research-only. It does not place orders, and this work is not strategy backtesting or detector-performance evidence.


### Checkpoint 9 — private Realtime consumer and archive recovery (implementation added; CI pending)

- Added `src/silent_pattern_ai/supabase_realtime.py` using the official asynchronous Supabase Python client through an optional pinned `realtime` extra (`supabase==2.34.2`). The base detector package remains dependency-free.
- The watcher joins only `user:<verified-user-id>:market-candles` as a private channel and listens for `candles_archived`.
- Broadcast payloads are treated only as wake-up hints. Candle contents are always read from the owner-scoped durable REST archive.
- Added composite keyset REST reads to `SupabaseArchiveReader`: initial warm start retrieves the latest 500; subsequent fetches retrieve rows after `(opened_at, idempotency_key)` in ascending pages of up to 1,000, so separate archive rows sharing a candle timestamp are not skipped.
- The watcher performs an initial archive sync, wakes immediately on broadcast or channel failure, polls periodically even without broadcasts, refreshes the JWT through a caller-supplied token provider, and reconnects with bounded exponential backoff. Reconnect recovery resumes from the last delivered composite cursor.
- Callback handlers may be synchronous or asynchronous. One watcher instance handles one symbol/timeframe; a supervisor can run multiple series.
- Added tests with injected fake Realtime clients and archive readers. They test private topic selection, auth-token propagation, notification-triggered cursor reads, delivery ordering, disconnect detection, reconnect recovery and cleanup. GitHub Actions run #223 passed: **144 tests passed**, Ruff **All checks passed**, and the optional Supabase SDK extra installed successfully. Tests are controlled mechanics fixtures, not live Supabase or market-data validation.
- Supabase's current Realtime Replay feature was reviewed (GA 2026-12-11). The producer does not persist websocket broadcasts, and Replay has finite retention/limits; it is not the durable recovery mechanism. The candle table remains the source of truth.
- Setup and usage are documented in `docs/SUPABASE_REALTIME_WATCHER.md`.

Still required before calling checkpoint 9 live-verified:
- CI must pass for the cursor reader and watcher.
- Configure and verify Auth redirect URLs and disable Realtime **Allow public access** in the Supabase dashboard.
- Run a real authenticated browser sign-in, archive a BiQuote closed candle, and verify it is readable only by that user.
- Run the Python watcher with a current user JWT, observe a private Broadcast, disconnect/reconnect it, and confirm the REST cursor catches up without duplicates or gaps.
- Validate live provider close flags, volume provenance, cadence and retention. No claim of complete historical coverage or predictive performance is made.


## Live scanner orchestration — confirmed-candle vertical slice (CI verified)

Added `src/silent_pattern_ai/live_scanner.py` and `tests/test_live_scanner.py`.

- The scanner consumes the snapshot-aware `ArchiveDelivery` contract from the private Realtime watcher.
- `INITIAL_SNAPSHOT` only seeds bounded per-symbol/timeframe context. Detectors are not run on the warm-start history, so old historical patterns cannot be misrepresented as fresh live signals.
- `INCREMENTAL` deliveries run registered detectors chronologically against immutable contexts containing only candles closed by the current candle close.
- Empty initial archives are explicitly represented; the first subsequently archived candle is delivered as incremental rather than being misclassified as warm-start history.
- Enforces explicit provider close evidence, timezone-aware timestamps, observation-after-close, valid OHLC, optional volume integrity, chronological non-overlap and provider/feed consistency.
- Deduplicates repeated idempotency keys and identical repeated bars; rejects conflicting same-time bars and out-of-order updates.
- A provider/feed change resets the series rather than mixing data sources.
- Detector failures are isolated and surfaced as PARTIAL results; malformed detector evidence is rejected. Newly emitted evidence is deduplicated by detector/version/pattern/confirmation timestamp.
- No score, probability, profitability claim, entry/SL/TP, strategy backtest or broker execution is introduced. Ranking remains deferred until independently validated rules exist.

GitHub Actions run #239 passed: **151 tests passed**, Ruff **All checks passed**, and the pinned optional Supabase Python SDK installed successfully. These tests validate controlled software mechanics only; they do not establish live BiQuote behaviour or detector effectiveness on genuine market data.

See `docs/LIVE_SCANNER.md` and `docs/SUPABASE_REALTIME_WATCHER.md`.

### Remaining live acceptance gates

- Set Auth Site URL/redirect allowlist and disable Realtime **Allow public access** in Supabase dashboard.
- Complete a real account sign-in and confirm a closed BiQuote candle is inserted into the authenticated user's archive.
- Run the Python watcher against that same verified user session and confirm private Broadcast delivery, token refresh, reconnect and cursor catch-up with real messages.
- Validate live close flags, provider volume semantics, feed cadence and archive coverage before describing the scanner as live-verified.


## Checkpoint 12 — risk management (initial contract implemented; CI pending)

Added `src/silent_pattern_ai/risk.py`, `tests/test_risk.py` and `docs/CHECKPOINT_12_RISK.md`. The risk evaluator defaults to 1% equity risk per trade, 2% maximum session drawdown, 100% maximum portfolio exposure (no leverage), and a three-consecutive-loss lock. Position size requires explicit entry/stop prices, includes configured round-trip fee/spread/slippage estimates, rounds down to the caller's quantity step, and rejects missing/invalid stop evidence. The caller must supply current/session-start equity, exposure, consecutive-loss count, and a matching session identifier; no timezone or session calendar is guessed.

This is a standalone deterministic risk gate and is not yet wired into the event-driven simulator callback. It does not infer closed-trade outcomes or reset sessions. Controlled unit tests are software checks only. No genuine historical market data, strategy backtest, predictive accuracy or profitability claim is involved. Broker execution remains disabled.


Checkpoint 12 lint follow-up: the initial CI attempt reported only import-order and test-style Ruff findings; the implementation tests passed (173 tests). Those formatting findings were corrected in subsequent commits. Final post-fix CI confirmation is still pending and the checkpoint must not be called fully verified until that run succeeds.


### Checkpoint 12 — simulator risk integration and accounting (CI verified)

Integrated the optional risk gate into the event-driven simulator. Risk-enabled runs require a caller-supplied session identifier function and an explicit stop on every opening signal. Entry quantity is calculated at the next-bar execution open and capped by stop-distance risk and remaining exposure. Missing stops, drawdown locks, consecutive-loss locks and exposure limits reject entry before fill.

Portfolio snapshots expose session drawdown and consecutive losing closed trades; results expose maximum observed session drawdown, completed trades and ending loss streak. Session calendar/timezone remains caller-defined. Tests use controlled fixtures only; no historical strategy backtest or profitability experiment was run. Broker execution remains disabled.


## Verification update — CI passed

GitHub Actions run #266 on commit `1f0008f1ed130c4c300c59e9f940bbab0aef0865` succeeded: **177 tests passed** and Ruff reported **All checks passed**. These are controlled software tests only, not a strategy performance experiment or market-effectiveness validation.


## Checkpoint 13 — chronological validation and robustness diagnostics (implementation added; CI pending)

Added `src/silent_pattern_ai/validation.py`, `tests/test_validation.py` and
`docs/CHECKPOINT_13_VALIDATION.md`.

- Chronological untouched holdout split with explicit embargo.
- Expanding and rolling walk-forward folds with fixed, non-overlapping test windows.
- Seeded percentile bootstrap confidence interval for caller-supplied observations.
- Seeded Monte Carlo resampling of caller-supplied period returns, with terminal-equity
  and maximum-drawdown percentiles.
- Explicit limits: IID resampling does not preserve serial dependence, volatility
  clustering or regime changes; these outputs are scenario diagnostics, not forecasts.
- No candle data was fetched, no strategy was run, and no historical strategy
  backtest or profitability experiment was performed.
- Initial CI run #271 passed all 186 tests but Ruff found two style findings. Both
  were corrected. GitHub Actions run #274 succeeded on commit
  `6ee386bbbf2478892c4e80409ece60d1c4aa7d70`: **186 tests passed** and Ruff
  reported **All checks passed**. These are controlled software tests only.


## Checkpoint 15 — independent evidence confluence slice (implemented; CI pending)

Added `src/silent_pattern_ai/evidence_confluence.py`, its controlled tests and `docs/CHECKPOINT_15_EVIDENCE.md`. Confirmed, point-in-time evidence is grouped by caller-defined independence groups so correlated detector outputs count once. Contradictory evidence inside one group is excluded; opposing independent groups return CONFLICT; incomplete/unconfirmed/future evidence cannot create direction. The result contains no numeric score, probability or confidence ranking. Existing trade-plan generation still requires separately supplied confirmed price evidence; this slice does not invent Entry/TP1/TP2/SL. Ranking calibration and automatic price proposals remain deferred until genuine-market validation in checkpoint 17.


## Checkpoint 16 — research report export slice

Added `src/silent_pattern_ai/research_report.py` with a deterministic report model
built from one or more scanner results for a single symbol/timeframe. It exports
JSON and Markdown, preserves provider/feed provenance only when consistent,
retains detector identity/version, timestamps, evidence, limitations and detector
issues, and leaves absent Entry/TP1/TP2/Stop Loss values empty. Mixed series are
rejected; duplicate issues and warnings are suppressed; PARTIAL scan state is
preserved.

Added `tests/test_research_report.py` and `docs/CHECKPOINT_16_REPORTS.md`.
This is a report/export foundation, not the finished interactive browser UI.
No market data was fetched for a report, no score or probability was created,
and no detector replay or strategy backtest was run. CI verification is pending.


Checkpoint 16 CI follow-up: report-export tests passed (199 tests) on the first
attempt; Ruff findings in the report renderer and test import ordering were
corrected. Final corrected source commit:
`4cb697f374ca30b8971e3c6680e858784c758b4e`. Fresh CI verification remains
required before accepting the export slice.
