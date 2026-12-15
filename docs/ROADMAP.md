# Development checkpoints

| Checkpoint | Deliverable | Status |
|---|---|---|
| 1 | Register the 16 research candidates | COMPLETE |
| 2 | Initial public-source and licence triage | INITIAL PASS — recheck before integration |
| 3 | Core package, shared models and repository documentation | COMPLETE |
| 4 | Full source, licence, dependency and maintenance audit | PENDING |
| 5 | Candle integrity, closed-bar and no-look-ahead test suite | FOUNDATION COMPLETE |
| 6 | Independent real-market detector evaluation | PENDING — genuine OHLCV dataset required |
| 7 | Cost-aware backtest and statistical validation harness | FOUNDATION ONLY |
| 8 | Final algorithm/dependency selection | PENDING |
| 9 | Detector integrations and normalized evidence | FIRST NATIVE ENGULFING DETECTOR IMPLEMENTED |
| 10 | Unified ranking and risk-level logic | PENDING |
| 11 | Research application interface | PENDING |
| 12 | Full regression, security and documentation review | PENDING |

## Current detector

The first native detector is a strict two-candle body-engulfing recognizer. It requires two fully closed candles and reports a detector-specific pattern observation only. It does not generate entries, targets, stops, or profitability claims.

## Replay status

A chronological replay harness now evaluates a detector using only the candle prefix available at each close. It validates the input series and records timestamped observations. This establishes replay mechanics, not trading performance. Genuine market OHLCV replay remains pending until a traceable dataset is supplied or acquired.

## Current gate

Unit tests establish implementation behaviour only. No historical market performance, accuracy, or profitability claim is approved. A separate cost-aware strategy backtester is still required.
