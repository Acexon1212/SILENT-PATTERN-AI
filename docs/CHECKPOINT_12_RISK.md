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


## Simulator integration update

The event-driven simulator now accepts an optional `RiskPolicy` and caller-provided `session_id_for(timestamp)`. When enabled, each new long entry is sized against the next-bar execution open using the signal's explicit `stop_price`; missing stop evidence is rejected. The risk gate runs before the simulated fill, and accepted quantities are capped by both risk budget and remaining portfolio exposure. Existing long-only and cash-backed restrictions remain.

Portfolio snapshots now include the caller-defined session identifier, session drawdown and consecutive losing closed-trade count. The result reports maximum observed session drawdown, completed trade count and ending loss streak. A closed trade is counted only when the position returns to flat; net trade P&L accounts for allocated entry and exit fees when updating the loss streak.

The simulator does not guess a trading day or timezone. The caller's session identifier function defines the boundary. Controlled tests validate arithmetic and state transitions only; they are not historical performance testing.


## Verification update — CI passed

GitHub Actions run #266 on commit `1f0008f1ed130c4c300c59e9f940bbab0aef0865` succeeded: **177 tests passed** and Ruff reported **All checks passed**. These are controlled software tests only, not a strategy performance experiment or market-effectiveness validation.
