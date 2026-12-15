# Institutional structure zones — research methods

## Additional Phase 6 detector slice

### Breaker blocks
A previously detected order block becomes a breaker candidate only after a later closed candle invalidates its source zone. A subsequent candle must revisit the zone before status becomes RETESTED. Bullish order-block invalidation below the zone produces a bearish breaker candidate; bearish invalidation above produces a bullish candidate. The invalidation candle cannot also be the retest.

### Mitigation blocks
This implementation classifies a non-invalidated order block with a recorded first retest as a mitigation candidate. This is intentionally a narrow operational definition; SMC/ICT literature and implementations differ. It must not be presented as a universal definition.

### Premium and discount
The dealing range uses the most recently confirmed swing high and swing low. Equilibrium is their midpoint; prices above are in the premium half and prices below are in the discount half. No range is returned unless both confirmed anchors exist and high exceeds low. The selected swing anchors are reported with timestamps.

### Liquidity pools
Confirmed equal-high and equal-low clusters are exposed as buy-side and sell-side liquidity-pool candidates. The pool price is the cluster average and the members retain pivot timestamps. A pool is not proof that resting orders exist at that price.

## Validation boundaries
All methods use the shared closed-candle validation from the market-structure/order-block modules. Right-hand swing confirmation delays are retained. Tests use controlled fixtures and establish software mechanics only. They do not establish real-market predictive accuracy, execution feasibility, or profitability. No entries, stops, targets or trade instructions are generated.

## Still pending
Fibonacci confluence levels, harmonic pattern families, volume-based confirmation when the source explicitly provides trustworthy volume, broader real-market detector replay and multi-timeframe confluence remain pending.
