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


## Additional detector families added

See `INSTITUTIONAL_ZONES_RESEARCH.md` for breaker-block, mitigation-block, premium/discount and liquidity-pool heuristics.

### Fibonacci retracement
Native retracement levels (0.236, 0.382, 0.500, 0.618 and 0.786 by default) are calculated from the latest confirmed swing high/low. The anchor timestamps and direction are retained. These are reference levels only, not standalone support/resistance guarantees.

### Harmonic pattern: Gartley
A first strict XABCD Gartley detector is implemented using confirmed alternating swing pivots. It checks AB/XA near 0.618, BC/AB within the configured 0.382–0.886 band, CD/BC within 1.272–1.618, and AD/XA near 0.786. Ratio tolerance is explicit and configurable. The pattern is only available after all five pivots are confirmed by `as_of`.

Only the Gartley family is implemented in this slice. Bat, Butterfly, Crab, Shark and Cypher families remain pending. Ratio matches are geometry labels, not predictive evidence.


### Additional harmonic families
The harmonic engine now supports Gartley, Bat, Butterfly and Crab ratio templates through one shared detector. Each family has explicit AB/XA, BC/AB, CD/BC and AD/XA ranges; the tolerance widens each boundary. The original Gartley-only function remains as a compatibility wrapper. Patterns are only emitted from five alternating pivots whose confirmation timestamps are no later than `as_of`.

Shark and Cypher are not implemented. The current implementation is a completed-pivot geometric classifier; it does not project a future D point, estimate a probability, or prove that a pattern will reverse.
