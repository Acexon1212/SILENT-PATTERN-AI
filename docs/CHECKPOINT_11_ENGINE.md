# Checkpoint 11 — minimal event-driven simulator

## What this implements

The simulator in \`src/silent_pattern_ai/engine.py\` is a deterministic software execution model. It consumes a caller-supplied, chronologically ordered candle sequence and a strategy callback. It does not fetch data, train a model, discover strategies, connect to a broker or place orders.

- Strategy callbacks run only after each supplied candle closes.
- Signals must reference that exact closed candle and have a decision timestamp no earlier than its close.
- A signal can execute only at the next supplied candle's open. It cannot fill on its signal candle.
- Buy and sell fills apply half the quoted spread plus per-side slippage; fees are charged on filled notional.
- The portfolio is cash-backed and long-only. Short targets and unaffordable all-or-none orders are rejected.
- Cash, units, average entry price, realized/unrealized P&L, market value, equity and cumulative fees are recorded per candle.
- Duplicate signal IDs are ignored.
- Invalid OHLC, overlapping/out-of-order candles, mixed series and invalid volume metadata are rejected.

## Boundaries and limitations

This is not a production-grade exchange simulator. It does not model partial fills, order-book depth, market impact, latency, funding, borrow, margin, leverage, limit/stop orders, exchange calendars or intrabar stop/target ordering. It treats the next supplied bar as the next execution opportunity; the caller must supply a calendar-aware, gap-audited dataset and must not silently skip missing expected bars.

A signal with no later candle remains unfilled and is not counted as an order. Positions remaining at the end are marked to the final candle close and remain open.

## Test policy

Unit tests use small controlled fixture candles solely to test program behaviour. They are not historical market research, detector replay, strategy backtesting evidence, or a profitability estimate. No market-performance result is produced by this checkpoint.

## Next

Checkpoint 12 should add complete accounting invariants, position sizing and risk controls, audit logs, and explicit reporting of open positions and drawdown. It must continue to keep shorting, leverage and broker execution disabled unless separately specified and tested.
