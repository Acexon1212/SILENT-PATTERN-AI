# Architecture

## Processing layers

1. **Market data and integrity** — ingestion adapters, symbol/timeframe normalization, OHLCV validation, timestamp and gap checks, closed-candle boundaries.
2. **Independent detector engines** — candlestick, classical chart, harmonic, SMC/ICT, indicator context, and volume/price-action modules. Each detector has a stable ID and version.
3. **Evidence normalization** — common pattern evidence schema, provenance, detector-specific limitations, duplicate suppression.
4. **Context and ranking** — trend, momentum, volatility, volume, multi-timeframe alignment, conflict handling. Confluence is not treated as independent evidence when inputs overlap.
5. **Risk-level proposal** — entry, TP1, TP2, stop-loss and risk/reward only when detector rules support defensible levels. Otherwise leave levels absent or mark them provisional in the application.
6. **Independent validation** — event-driven simulation, realistic costs, chronological splits, walk-forward and untouched out-of-sample tests, robustness and multiple-testing controls.
7. **Application layer** — research screens, scanner, pattern explanations, audit trail and paper-trading records. No live execution in the initial scope.

## Non-negotiable research controls

- A historical decision at time T may use only data available at or before T.
- A pattern is not confirmed until its documented confirmation candle is closed.
- Pivot-based detectors must account for right-side confirmation delay.
- No random train/test shuffling for time series.
- Include fees, spread, slippage and funding/borrow costs where applicable.
- Report sample size, market, timeframe, date range, trade frequency, drawdown and uncertainty alongside win rate.
- Keep detector accuracy, signal quality and strategy profitability as separate metrics.
- Preserve negative and inconclusive test outcomes.
- Do not combine correlated detector votes as if they were independent confirmations.

## Integration policy

Third-party code is not copied into the core until its source, exact licence, dependencies, maintenance state, data assumptions, repaint behaviour and tests are reviewed. GPL, non-commercial and other restrictive licences require a deliberate compatibility decision before distribution.
