# Pivot-point and multi-timeframe research

**Status:** Formula/API audit completed; native pivot calculator, completed-session aggregation, completed-period aggregation and trade-plan geometry helper implemented and CI-verified. Instrument calendars and SILENT CORE live-data integration remain separate.

## Question

The existing 16-candidate audit was checked for classic floor-trader pivot-point levels (PP, R1-R3, S1-S3 and variants). None of the 16 is presently documented as providing a complete, reusable classic/Fibonacci/Camarilla/Woodie/DeMark pivot-level module. Some candidates use swing pivots or pivot highs/lows to confirm chart patterns; those are not the same as formula-based pivot-point support/resistance.

## New candidate #17: QuanTAlib

Repository: https://github.com/mihakralj/QuanTAlib

- Apache-2.0.
- Python package: `pip install quantalib`; also provides C# and PineScript implementations.
- Documents 447 indicators and explicitly lists Classic, Camarilla, DeMark, Extended Traditional, Fibonacci and Woodie pivot families.
- Repository documents cross-checking indicator outputs against TA-Lib, Tulip, Skender and pandas-ta where applicable, plus streaming and batch APIs.
- Good fit for evaluation because the project is Python-based and the library has a Python distribution. Its pivot calculations are a reusable formula component, not a complete multi-timeframe signal or trade-plan engine.
- The repository's validation claims must be independently checked for the exact pivot methods and API version we use. Do not interpret generated/GBM test data as evidence of profitability.

Disposition: **SELECTED FOR TECHNICAL EVALUATION**, not yet an approved dependency. First verify Python API coverage for every pivot family, formulas, output shape, timezone/period boundaries, prior-completed-bar semantics, and parity with independently calculated reference fixtures.

## Other strong research reference: mtdata-mcp

Repository: https://github.com/emerzon/mtdata-mcp

Its documented read-only level tools are unusually close to the desired workflow:
- `pivot_compute_points`: classic, Fibonacci, Camarilla, Woodie and DeMark from the last completed OHLC bar, with an `as_of` cutoff.
- `support_resistance_levels`: M15/H1/H4/D1 multi-timeframe level clustering, touch/reaction scoring, ATR normalization and optional volume weighting.
- `confluence_levels`: combines formula pivots, historical S/R, Fibonacci and optional volume profile.
- Its documentation explicitly says levels are descriptive analytics, not predictions or signals.

However, it is a Windows-first MetaTrader 5 toolkit requiring a running MT5 terminal; the repository also contains tools capable of placing real orders. That makes it a poor direct dependency for this read-only SILENT CORE/BiQuote architecture. Use its level methodology as a research reference only; do not import its trading/execution surface.

## Other reviewed candidate

Bipins.Trading (https://github.com/bipindra/Bipins.Trading) documents Classic, Fibonacci, Camarilla, Woodie and DeMark pivots, plus ATR-based position sizing and a broker-agnostic strategy/backtest engine. It is C#/.NET, so it is less suitable than QuanTAlib for direct use in this Python project. Keep as a secondary reference, not a selected dependency.

## Multi-timeframe analysis contract

Use only data supplied by SILENT CORE. Each timeframe is independently timestamped and must use completed candles for confirmed analysis.

| Timeframe | Responsibility |
|---|---|
| 1D | Major market regime and weekly/daily structural context |
| 4H | Primary directional bias and major support/resistance |
| 1H | Intraday trend, daily pivot interaction and important levels |
| 15M | Setup structure, retest/rejection/breakout confirmation |
| 5M | Preferred entry refinement |
| 2M / 1M | Optional precision entry only if SILENT CORE actually supplies reliable candles; never required for a valid setup |

Daily pivots for the active session must use the previous completed daily candle, not the current unfinished daily candle. Weekly pivots likewise use the previous completed weekly candle. Timezone/session boundaries must be explicit and consistent with the instrument's market convention; crypto's 24/7 daily boundary must not be confused with FX broker-day boundaries.

## Trade-plan output

For a qualified long or short setup, return:
- Direction and setup type.
- Entry or entry zone, plus the exact closed-candle trigger that activates it.
- TP1: nearest credible opposing level / first objective.
- TP2: next credible objective, not merely a fixed multiple if structure provides a better target.
- SL: beyond the structural invalidation point with a volatility-aware buffer.
- Risk in price units and R-multiple to each target.
- Supporting timeframe evidence, pivot method/period, source candle close, data freshness and invalidation condition.

Long example logic: a higher-timeframe bullish bias, a 15M support/pivot reaction or confirmed breakout-retest, then a closed 5M (or optional 1M/2M) trigger. SL sits beyond the invalidating swing/support with a volatility buffer; TP1/TP2 use the next credible resistance/pivot/confluence zones.

Short logic is mirrored. If higher timeframes conflict, the setup is incomplete or countertrend and must be labelled accordingly. If no valid structural stop or adequate target space exists, output WAIT / no trade plan rather than manufacturing levels.

No pivot level is itself a buy/sell signal. A touch, cross, or confluence score is evidence only; candle confirmation, market structure and risk checks remain necessary. Scores are not probabilities.

## Acceptance tests before integration

1. Unit tests for all pivot formulas against hand-calculated fixtures.
2. Prior-completed-period tests across daily and weekly boundaries, including weekends, daylight-saving changes where relevant, and missing bars.
3. No look-ahead: historical `as_of` calculations must not read any later candle.
4. Multi-timeframe alignment tests with missing/stale timeframe data.
5. Closed-candle confirmation and deterministic replay.
6. Entry/TP1/TP2/SL geometry tests for long and short setups, including invalidation and zero/negative reward-to-risk rejection.
7. Cross-check selected methods against QuanTAlib outputs and an independent formula implementation.
8. Test with genuine SILENT CORE candles only after the live bridge is working; no fabricated performance claims.

## Decision

Evaluate QuanTAlib as the pivot formula library. Implement SILENT-PATTERN-AI's multi-timeframe confluence and trade-plan logic in its own native module so it remains compatible with SILENT CORE's data contract and does not inherit a broker execution dependency. Do not integrate mtdata-mcp as a runtime dependency.


## Implementation status: native pivot calculator

Implemented in `src/silent_pattern_ai/pivot_points.py`:

- Classic PP/R1-R3/S1-S3.
- Fibonacci PP/R1-R3/S1-S3.
- Camarilla PP/R1-R4/S1-S4, using the audited QuanTAlib constants.
- Woodie PP/R1-R3/S1-S3.
- DeMark PP/R1/S1, including bullish, bearish and equal open/close branches.
- Source-candle timestamp provenance and an explicit timezone-aware `as_of` cutoff. A candle closing after `as_of` is rejected.
- Trade-plan geometry helper selects the two nearest valid target levels and calculates risk/reward, but does not invent or discover entry, stop, or target levels.

Unit tests are in `tests/test_pivot_points.py` and `tests/test_sessions.py`. GitHub Actions run #85 passed: 72 tests passed and Ruff reported all checks passed. The pivot suite includes non-symmetric hand-calculated fixtures for all five methods and all DeMark branches. The session suite covers completed-session and weekly aggregation, continuity, missing/duplicate/overlapping/mixed bars, invalid OHLCV, cutoff enforcement, DST-offset handling, market-closure gaps and aggregate-to-pivot causality. These tests verify formulas, data integrity and causal aggregation; they do not establish market effectiveness, instrument-calendar correctness, multi-timeframe signal quality or live SILENT CORE operation.

### Important integration boundary

The calculator receives a completed source candle. The separate `sessions.py` module now aggregates raw intraday bars into a fully covered completed session and completed session candles into a larger period such as a week. It does not decide which session applies to each instrument: the caller must supply explicit market-session windows and expected source intervals. Daily pivots must use the previous completed daily session; weekly pivots must use the previous completed week. A generic previous 1H/4H bar must never be silently substituted for a daily/weekly session candle.

The trade-plan helper is a geometry validator only. The eventual signal engine must source entry triggers, invalidation stops and target candidates from closed-candle market structure and validated pivot/S/R confluence. If fewer than two valid targets or no valid stop exists, it returns no plan / WAIT.


## Completed-session aggregation implementation

Added `src/silent_pattern_ai/sessions.py` with `aggregate_completed_session` and `aggregate_completed_period`. The first aggregates source bars that exactly cover a caller-supplied completed session; the second builds a larger period (such as a weekly candle) from one completed candle per expected session and permits explicit market-closure gaps such as weekends. The caller supplies timezone-aware session open/close, the information cutoff (`as_of`), target timeframe and expected source-bar duration.

The aggregator rejects:
- a session not yet closed at `as_of`;
- naive timestamps or non-positive intervals;
- missing, duplicate, overlapping, out-of-order or partial bars;
- mixed symbols/timeframes;
- bars extending outside the session;
- malformed/non-finite OHLCV and negative volume.

Durations and continuity are checked in UTC, including across daylight-saving offset changes. The module deliberately does not guess crypto day boundaries, FX broker rollovers, exchange calendars, holidays or DST rules. The caller must supply the instrument-specific calendar/session window. This is necessary because one universal WAT or UTC boundary would silently misclassify some instruments.

A completed daily candle can now be built from a fully covered intraday sequence. A weekly candle can be built from the expected completed daily sessions, including market-closure gaps, with one matching candle required for every expected session. Both can be passed into `calculate_pivot_levels`. The pivot calculator still enforces `source_closed_at <= as_of`. This is a reusable aggregation primitive, not a live SILENT CORE feed integration and not a complete exchange-calendar service.

Tests cover complete aggregation, OHLCV aggregation, forming-session rejection, gaps, duplicates, out-of-order/mixed series, partial bars, naive timestamps, non-finite values, negative volume, cutoff enforcement, a DST offset transition, weekly aggregation across market closures, missing weekly sessions, overlapping/mismatched expected sessions, and the aggregate-to-pivot causal path.

### Phase 4 boundary

The native formula and completed-session aggregation layer is implemented and CI-verified (72 tests passed; Ruff clean in workflow run #85). Market-specific calendar definitions, actual SILENT CORE candle ingestion, weekly holiday calendars and live MTF signal generation remain outside this phase and belong to the SILENT CORE integration / multi-timeframe analysis checkpoints. No trade signal or entry/stop/target is inferred by the pivot calculator.

## Style-aware, all-period pivot integration

The live research scanner now retrieves every CORE archive interval supported by the archive contract: 1m, 5m, 15m, 30m, 1h, 4h and 1d. It derives a completed prior-week candle from daily history when weekly coverage is sufficient.

| Style | Bias | Structure | Entry | Operative pivot source |
|---|---:|---:|---:|---:|
| Classic intraday | 1h | 15m | 5m | 15m |
| Fast / scalping | 15m | 5m | 1m | 15m |
| Slower intraday | 1d | 4h | 30m | 4h |

All available intraday sets plus daily/weekly context use Classic, Fibonacci, Camarilla, Woodie and DeMark formulas where defined. Only the selected style's operative pivot set can trigger the entry zone. Other intervals and daily/weekly pivots add confluence and may supply target references; they cannot replace a missing operative period.

The 0–100 pivot confluence score reports separate components for operative-level proximity, distinct operative-family agreement, other intraday periods, daily/weekly context, confirmed-pattern alignment and market-structure alignment. It is a heuristic evidence score, not a probability, backtest or predictive-performance claim.

A separate signal authorization rule remains in force: a pattern detector result or forward-return event study is not a strategy backtest. When the price geometry, style-matched pivot support/resistance, confirmed market structure, premium/discount location and 50/100 pivot-confluence floor agree, the app may show an Entry/TP1/TP2/SL **PROVISIONAL RESEARCH PLAN**. This exposes the levels without representing them as a qualified signal. Promotion to **CONDITIONAL** requires a matching pattern family with a reproducible strategy-backtest record (at least 30 closed trades, positive net expectancy, profit factor >= 1.2, genuine out-of-sample evaluation, costs included, and dataset/report provenance), and the validated pattern signal must itself be BUY or SELL. No qualifying strategy-backtest records are currently registered in the API, so any plan generated from the current registry remains explicitly PROVISIONAL; the qualified pattern signal remains WAIT until a valid record is supplied.

Live acceptance is still required for each instrument: all levels are built only from available authenticated CORE archive candles; UTC daily/weekly boundaries may differ from broker FX rollover or exchange session boundaries.
