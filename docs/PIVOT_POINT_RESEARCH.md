# Pivot-point and multi-timeframe research

**Status:** Research complete; candidate registered for evaluation. No pivot code or trading logic has been integrated yet.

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
