# Phase 7 — Multi-timeframe analysis engine

## First implementation slice

`multi_timeframe.py` compares independent closed-candle structure results for D1, 4H, 1H, 15M and 5M by default.

For each timeframe it records:
- Readiness: READY, MISSING or INSUFFICIENT_HISTORY.
- Directional bias: BULLISH, BEARISH, NEUTRAL or UNAVAILABLE.
- Latest closed-candle timestamp and number of supplied candles.
- Market-structure regime and latest close-based break direction.
- Source market-structure limitations.

## Alignment policy

- D1, 4H and 1H form the higher-timeframe bias group.
- All required frames must be ready before overall alignment can be ALIGNED.
- All required frames must agree directionally for BULLISH or BEARISH alignment.
- A missing frame, insufficient history, neutral regime or disagreement produces WAIT.
- The engine does not infer freshness from a fixed wall-clock threshold because FX sessions, crypto sessions and instrument calendars differ. Coverage/session calendars remain explicit upstream responsibilities.
- Each timeframe is analyzed independently and only with candles closed by the common `as_of` timestamp.
- 1M and 2M can be included only by explicitly supplying them in `required_timeframes` after reliable source coverage is established.

## Boundaries

This is descriptive confluence evidence, not a trade signal. It does not generate entries, TP1, TP2, stop loss, position sizing, win probability or profitability estimates. It does not replace detector replay or strategy backtesting.

## Verification

Controlled fixtures test five-timeframe bullish agreement, lower-timeframe conflict, missing and short histories, and future-candle rejection. These tests establish code mechanics only; genuine SILENT CORE history and market-calendar alignment are still required for live validation.


## Five-state directional meter

The analysis exposes a weighted gauge: STRONG_SELL, SELL, NEUTRAL, BUY and STRONG_BUY. Its score ranges from -100 to +100. D1, 4H and 1H carry more weight than 15M and 5M, so lower-timeframe noise cannot outweigh all higher-timeframe evidence. Unknown explicitly supplied frames receive a conservative weight of 1.

The gauge may move as each new closed candle changes the evidence. It is not a probability, forecast or guarantee. Coverage is reported separately. Missing or short frames reduce coverage and keep overall analysis at WAIT even when the available frames produce a directional reading.

Provider provenance, expected-session coverage, gap counts, freshness and session alignment remain to be implemented with explicit caller-supplied metadata and calendars. No universal interval or staleness threshold is assumed.

## Provider provenance, coverage and freshness

The coverage module adds a caller-supplied provenance contract (provider, optional feed, retrieval timestamp and calendar identifier) and checks candle duration, chronological gaps/overlaps, future closes, freshness and optional explicit session windows. The caller must provide the expected candle interval and maximum age; no exchange calendar, market hours or universal stale threshold is guessed.

The MTF engine accepts optional per-timeframe coverage reports. A non-READY report (including STALE, INCOMPLETE or INVALID) blocks that timeframe from directional alignment and therefore keeps the aggregate at WAIT. Provider, gap count, age, freshness and session-alignment state are exposed per timeframe. Without a report, these fields remain UNASSESSED.

## Institutional and harmonic evidence

The MTF engine accepts PatternEvidence per timeframe. Only CONFIRMED evidence observed by as_of, for the matching symbol and timeframe, is exposed. Developing or future-observed patterns are excluded. Pattern labels remain a separate evidence layer and do not cast extra directional-meter votes, avoiding double-counting correlated detector outputs.

These additions use controlled fixtures. Provider names and calendar identifiers are caller-supplied metadata, not cryptographic provider authentication. Real BiQuote payload semantics and actual SILENT CORE integration remain later bridge gates.

## User-requested timeframe presets

The preset module `timeframe_presets.py` implements these exact pairings:

- **Classic intraday:** 1H context/trend, 15M structure, 5M execution.
- **Fast-paced/scalping:** select either 1H or 15M context, then either 5M or 1M execution.
- **Slower intraday:** select either 1D or 4H context, then either 30M or 15M setup.

Only the selected frames are required for that preset. In particular, classic intraday does not wait for D1 or 4H data. The context bias is calculated from the selected context frame(s), while the structure/setup and execution frames remain separate evidence roles.

All selected frames must still have valid closed-candle data and pass coverage checks before the aggregate can be ALIGNED. Missing, stale, insufficient or conflicting required data produces WAIT. The presets define analysis roles only; they do not create entries, stops, targets, signals or performance claims. The fast and slower presets require the caller to select one permitted option for each role rather than silently choosing a timeframe.
