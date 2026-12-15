# Market-structure detector research and implementation

## Scope

The native market-structure module provides causal, descriptive evidence from one
symbol/timeframe series of closed OHLC candles. It does not produce trade entries,
targets, stops, probabilities, or profitability claims.

Implementation: `src/silent_pattern_ai/market_structure.py`.

## Implemented primitives

- Swing highs/lows: strict local extrema with configurable left/right bars. A point
  is not available until every right-hand confirmation candle has closed.
- BOS/CHoCH: close-based breaks of the latest confirmed swing levels. A wick-only
  excursion is not a structure break. BOS/CHoCH labels depend on the observed
  preceding break direction; unknown prior trend is labelled BOS on first break.
- EQH/EQL: clusters of confirmed swing prices using configurable relative tolerance.
- Liquidity sweeps: a candle trades beyond a previously confirmed swing and closes
  back inside that level. BUY_SIDE and SELL_SIDE identify the liquidity side swept;
  they are not trade directions.
- Support/resistance zones: clusters of confirmed swing highs/lows using relative
  tolerance. These are simple price clusters, not order-flow-derived institutional zones.
- Trend/range state: based on close-confirmed break sequence. With no qualifying
  break, output is RANGE_OR_UNCONFIRMED; conflicting recent break directions are
  TRANSITIONING.
- Displacement: candle body divided by simple rolling ATR, with configurable
  threshold. It does not imply volume confirmation.

## Causality and validation

- All input candles must be timezone-aware, chronological, non-overlapping, from one
  symbol and timeframe, and closed by `as_of`.
- OHLC values must be finite and internally consistent; volume must be non-negative.
- Swing confirmation time is the close of the final right-hand bar.
- BOS/CHoCH uses candle close, not wick alone.
- Sweeps use only swing levels confirmed before the sweep candle closes.
- ATR uses only the current and preceding closed candles.
- Missing market intervals are not silently synthesized. This module does not infer
  exchange calendars or validate expected interval continuity.

## Known limitations / next research

1. Equal-level and zone tolerances are fixed relative-price thresholds, not volatility
   adaptive or instrument calibrated.
2. Swing tie handling is strict: equal highs/lows inside the pivot window do not
   create a swing at that candidate.
3. The simple trend state is not a complete HH/HL/LH/LL state machine.
4. BOS/CHoCH can be sensitive to the chosen swing window; robustness needs replay
   against genuine archived candles.
5. Sweeps do not yet incorporate equal-level pools, session context, spread, volume,
   or order-flow evidence.
6. Displacement uses simple rolling ATR rather than Wilder-smoothed ATR.
7. No entry/SL/TP is derived here. That belongs to a later confluence and trade-plan
   layer and must be based on actual closed-candle structure.

## Validation boundary

Unit tests use controlled fixtures to verify algorithm mechanics and causality. They
are not market-performance tests. Real-market detector replay remains blocked on
traceable closed-candle history from the SILENT CORE bridge.
