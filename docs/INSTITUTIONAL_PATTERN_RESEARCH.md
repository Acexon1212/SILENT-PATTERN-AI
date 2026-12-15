# Phase 6 — Institutional pattern detection

## Implemented first vertical slice

### Fair Value Gaps (FVG)
- Three-candle wick-gap definition: bullish when candle 3 low is above candle 1 high; bearish when candle 3 high is below candle 1 low.
- Confirmation timestamp is the close of candle 3. The detector rejects forming/future candles.
- Subsequent closed bars classify the zone as ACTIVE, PARTIALLY_MITIGATED or FILLED.
- A touch means range overlap; a full fill means price reaches the far boundary of the gap.
- The middle candle's body/direction is not an extra requirement in this version.

### Order Blocks (OB)
- Explicit heuristic: a qualifying directional displacement candle selects the nearest opposite-colour candle within a bounded lookback.
- The selected candle's full high-low range is the zone.
- Displacement is body size divided by a simple rolling true-range average (ATR); the default threshold is 1.5.
- The OB is confirmed only when the impulse candle closes. Later closed bars can mark it MITIGATED or INVALIDATED.
- This is one reproducible heuristic, not a universal definition of an order block.

## Causality and limitations
- Inputs must be one chronological, non-overlapping symbol/timeframe series with timezone-aware timestamps and valid finite OHLCV.
- Every supplied candle must be closed by as_of.
- A pattern is never confirmed using its later mitigation or invalidation bars; those bars only update its current status.
- No volume/order-flow confirmation is inferred from OHLCV. Volume is retained by the shared Candle model but not used by these two detectors.
- No entry, stop, target, win probability, profitability or trade recommendation is produced.
- Unit tests use controlled fixtures to test detector mechanics, not real-market effectiveness.

## Next Phase 6 slices
Breaker blocks, mitigation-block classification, premium/discount ranges, liquidity pools, Fibonacci/harmonic patterns and optional volume-aware evidence remain pending. Each needs an explicit causal definition and independent tests before integration.
