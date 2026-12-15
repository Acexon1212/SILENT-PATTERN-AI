# Strategy backtesting contract — checkpoint 10

## Scope and separation

This contract defines how a future strategy simulator must behave. It does not implement a trading engine, run a historical experiment, estimate profitability, or connect to a broker.

Keep three systems separate:

1. **Live analysis** consumes SILENT CORE closed-candle events.
2. **Detector replay** evaluates detector evidence chronologically and makes no P&L claim.
3. **Strategy backtesting** simulates orders, fills, cash and positions under an explicit execution model.

A backtest result is a simulation conditional on its data and assumptions. It is never evidence of guaranteed future returns.

## Point-in-time data contract

- Every input candle must carry provider, feed, symbol, timeframe, open/close timestamps, observation timestamp, explicit close evidence and stable source identity.
- Only candles whose close time is at or before the strategy decision time are visible to the strategy.
- Data is one instrument/timeframe series per stream; mixed series, duplicates, overlaps, out-of-order bars, malformed OHLC and future observations are rejected.
- Missing intervals remain missing. Do not forward-fill OHLC, invent volume, or silently stitch different providers.
- Provider volume, tick count and unavailable volume remain distinct. Tick count is never treated as traded volume.
- Dataset manifests record provider, instrument, timeframe, UTC period, retrieval time, candle count, data-quality report and a SHA-256 fingerprint of the exact normalized dataset.

## Signal and order semantics

- A strategy emits a **desired signed position in units**, not a fill or a guaranteed trade. Positive means long exposure, zero means flat. Negative means short intent and must be rejected until a short-margin/borrow model is explicitly enabled.
- Each signal has a unique ID, strategy ID/version, symbol/timeframe, decision timestamp and source candle close timestamp.
- A signal is invalid if it uses a candle that had not closed by its decision timestamp.
- The engine converts desired position into an order delta relative to the current position. Duplicate signal IDs are idempotently ignored.
- Initial supported order type is market only. No limit-order queue, stop-order trigger or partial-fill model is implied.
- A signal based on a closed candle cannot fill at that candle's close. Its earliest eligible fill is the **next bar open**, provided the next bar is present, belongs to the same series and opens no earlier than the decision time.
- If the expected next bar is missing or the series has a gap, do not jump to a later bar and pretend the fill was immediate. Record an unfilled/expired order with the reason.
- A gap between the signal close and next open is real execution risk: use the next open as the reference price, not the signal candle close.
- Bar-only data cannot establish intrabar event order. The first vertical slice must not invent stop/target sequencing from OHLC highs and lows.

## Fill and cost model

For a market order using the next bar open as reference price:

- Buy fill = open × (1 + full_spread/2 + slippage_per_side).
- Sell fill = open × (1 − full_spread/2 − slippage_per_side).
- Fee = absolute filled notional × fee_rate_per_side.
- Spread is the full quoted spread; slippage and fees are per side. Do not charge the same cost twice.
- Cost assumptions must be finite, non-negative, explicit and recorded in the experiment manifest.
- The initial model is all-or-none at the modeled price. It does not model order-book depth, market impact, queue priority, latency, partial fills or liquidity constraints. Results must disclose these limitations.

## Order and portfolio lifecycle

The future engine must record each state transition with timestamps and reasons:

`CREATED → SUBMITTED → FILLED` or `CREATED/SUBMITTED → REJECTED/EXPIRED/CANCELLED`.

- A fill changes the position only when it is recorded; a signal alone never changes cash or holdings.
- Cash, position quantity, average entry cost, realized P&L, unrealized P&L and fees must be separately auditable.
- Initial engine scope is cash-backed long-only. Short exposure, leverage, margin, borrow fees, funding and liquidation are blocked until their accounting rules are implemented and tested.
- No negative cash or overspending is allowed in the initial cash-backed model.
- Every trade must link to its originating signal, order, fill, dataset and cost model.
- End-of-period open positions are marked to the last valid observed close and reported as open, not silently closed.

## Reproducible experiment manifest

Every run must persist:

- experiment ID and run timestamp;
- strategy ID, version and complete parameter set;
- exact dataset ID, provider/feed, instrument/timeframe, UTC start/end, retrieval timestamp, row count, quality summary and dataset SHA-256;
- code commit, package/runtime version and execution-model version;
- initial cash and currency;
- fee, spread and slippage assumptions;
- timezone/session calendar identifier;
- random seed where stochastic components are used;
- train/validation/test split label and whether the period was untouched.

Changing data, code, strategy parameters or execution assumptions creates a new experiment. Never overwrite or discard a prior negative or inconclusive result.

## First implementation boundary

Checkpoint 10 supplies contracts and semantics only. Checkpoint 11 may implement a minimal event-driven simulator after this contract is reviewed. Checkpoint 12 adds complete cost-aware accounting and risk metrics. Walk-forward and untouched out-of-sample diagnostics belong to checkpoint 13. Genuine-market strategy evaluation remains checkpoint 17 and requires traceable market data.

Synthetic/fixture candles are permitted only for software unit tests. They must never be used to claim strategy performance. No actual historical backtest is run by completing checkpoint 10.
