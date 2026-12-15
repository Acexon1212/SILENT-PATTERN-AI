# Checkpoint 12 — risk management and accounting contract

## Implemented risk gate
- Default per-trade risk budget: 1% of current equity.
- Default maximum session drawdown: 2% from caller-supplied session-start equity.
- Default maximum portfolio exposure: 100% of current equity (no leverage).
- Default consecutive-loss lock: three losses.
- Position size is derived only from explicit entry and stop prices. Missing or invalid stop evidence rejects the request; no stop is fabricated.
- Per-unit risk includes stop distance plus configured round-trip fee, spread and slippage estimates.
- Quantity is rounded down to the configured instrument quantity step.
- Existing exposure is included before sizing; the exposure cap cannot be exceeded.
- Session identifier must match. The caller owns timezone, trading-day/session boundaries and equity/exposure accounting.

## Scope and limitations
The new risk evaluator is a deterministic pre-trade research gate. It is not yet wired into the event-driven engine's strategy callback. It requires the caller to supply current equity, session-start equity, current exposure and consecutive-loss count. It does not infer realized trades or session resets. Short-side geometry is supported by the risk calculator, but the current simulator remains long-only and rejects short positions.

The 1%/2%/100%/three-loss values are configurable research defaults, not advice or guaranteed loss limits. Gaps, liquidity, market impact and execution uncertainty can cause real losses to exceed modeled stop risk. Costs are estimates, not venue-specific fills.

## Verification boundary
Unit tests use deterministic controlled fixtures solely to validate arithmetic and rejection rules. No historical market data was downloaded or replayed, no strategy backtest was run, and no predictive accuracy or profitability claim is made.
