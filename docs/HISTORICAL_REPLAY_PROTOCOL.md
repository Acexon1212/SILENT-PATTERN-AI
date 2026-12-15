# Historical replay protocol

## Purpose

Replay detector observations against a supplied historical OHLCV series in strict chronological order. This is a detector-causality and reproducibility harness, not a strategy profitability backtester.

## Rules

1. Input must be one structurally valid symbol/timeframe series with timezone-aware candle timestamps.
2. At each decision point, the detector receives only candles closed by that candle's close timestamp.
3. The replay records the candle index, decision timestamp, and normalized detector evidence.
4. Evidence timestamped after the decision time is rejected.
5. Invalid, overlapping, mixed-symbol, mixed-timeframe, or out-of-order series are rejected.
6. A replay result does not establish profitability, win rate, or predictive accuracy.

## Market-data evidence requirement

A meaningful real-market replay must use documented exchange or reputable market-provider OHLCV data, preserving source, symbol, timeframe, retrieval time, and any adjustments. Synthetic candles may be used for unit tests only, never to support real-market performance claims.

## Next validation stage

After detector replay is reproducible on genuine market data, a separate strategy layer must define entries, exits, position sizing, fees, spread, slippage, funding where applicable, and next-bar execution before any P&L or risk metric is reported.
