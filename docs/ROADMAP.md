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
| 9 | Normalize SILENT CORE candle events and persist traceable candle history | PENDING |
| 10 | Strategy backtesting engine contract and execution semantics | PENDING — after data contract |
| 11 | Minimal event-driven backtesting vertical slice | PENDING |
| 12 | Cost-aware accounting, portfolio and risk metrics | PENDING |
| 13 | Walk-forward, out-of-sample and robustness diagnostics | PENDING |
| 14 | Remaining detector families: classical, harmonic, SMC/ICT | PENDING — source/licence/causality gates apply |
| 15 | Unified evidence, confluence, ranking and level proposals | PENDING |
| 16 | Research application interface and reports | PENDING |
| 17 | Genuine-market detector and strategy evaluation | PENDING — traceable SILENT CORE data required |
| 18 | Full regression, security, licence and documentation review | PENDING |

## Development history

Existing architecture, replay, candidate research, SILENT CORE integration research, pivot engine, and backtesting roadmap details are retained in the sections below.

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

## Phase 3 — Candidate research and selection

**COMPLETE — source/feature/licence screening closed for the current 2026-12-15 public repository snapshots.** All 17 candidates are preserved in `CANDIDATE_REGISTER.md`; the detailed feature inventory remains in `REPOSITORY_FEATURE_AUDIT.md`. The register distinguishes verified licences, restricted/reference-only sources, missing licence, unavailable repository and the optional TA-Lib adapter. Completion documents candidate screening; it does not certify algorithm correctness or profitability. No candidate was removed and no unapproved source was copied.

## Phase 4 — Pivot-point calculations and completed-session inputs

**COMPLETE — formula engine and completed daily/weekly period aggregation have automated CI coverage.** Supports Classic, Fibonacci, Camarilla, Woodie and DeMark levels; timezone-aware as-of guard; source provenance; trade-plan geometry helper; intraday-to-session aggregation; and daily-session-to-week aggregation with explicit market-closure gaps, missing-session checks and DST-safe UTC duration checks. See `PIVOT_POINT_RESEARCH.md`.

Phase 4 does not claim to provide instrument calendars, a SILENT CORE live-feed bridge, market-structure-derived entry/SL/TP, or MTF confluence. A caller must supply the instrument's correct timezone/session boundaries and expected weekly session windows; the library intentionally does not guess market calendars or holidays.
