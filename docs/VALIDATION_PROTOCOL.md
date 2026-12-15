# Independent validation protocol

A detector is not approved for production ranking until the following protocol is completed and reviewed.

## 1. Dataset manifest

Record venue/provider, instrument, market type, timeframe, timezone, requested period, retrieval time, raw-file hash, candle count, missing intervals, duplicate timestamps, and any adjustments. Do not silently forward-fill OHLCV bars.

Use liquid and less-liquid instruments across crypto, FX and metals where data access and quality permit. Record venue-specific differences; do not merge incompatible feeds without normalization.

## 2. Causal detector replay

- Replay bars in chronological order.
- At each decision time, expose only bars whose close timestamp is at or before that time.
- Record the first time a pattern becomes visible and the later time it becomes confirmed.
- For pivot/fractal patterns, explicitly account for the right-side bars required to confirm a pivot.
- Re-run the same historical prefix as new bars arrive; previously confirmed events must not move or disappear unless the detector explicitly emits an invalidation event.
- Test gaps, duplicate bars, malformed OHLC, partial final candles and daylight-saving/timezone boundaries.

## 3. Evaluation splits

- Keep chronological training, validation and untouched test periods.
- Use walk-forward folds; never randomly shuffle time-series rows.
- Purge overlapping label/outcome windows and apply an embargo where needed.
- Freeze detector parameters before the final holdout.
- Keep a record of every tested parameter combination to expose multiple-testing bias.

## 4. Pattern metrics

Report per pattern, market and timeframe:
- Event count and eligible-bar count.
- Precision and recall only when a defensible ground-truth label exists.
- False positives per 1,000 eligible bars.
- Confirmation delay and time-to-invalidation.
- Forward returns over predeclared horizons, with distribution and confidence intervals.
- Stability by year, instrument and volatility regime.

Do not present a detector score as a calibrated probability unless calibration has been independently measured on held-out data.

## 5. Strategy metrics

Only when a detector is converted into a fully specified strategy, report:
- Net expectancy and average win/loss.
- Win rate with sample size and uncertainty interval.
- Profit factor and Sharpe/Sortino with stated sampling convention.
- Maximum drawdown and recovery time.
- Turnover, exposure and trade frequency.
- Fees, spread, slippage, funding/borrow and realistic fill assumptions.
- Sensitivity to costs and execution delay.

A pattern can detect a chart formation correctly while the associated strategy loses money. Keep those conclusions separate.

## 6. Approval gates

A candidate remains RESEARCH ONLY if its licence is unresolved, its code repaints, its results cannot be reproduced, the sample is inadequate, or the out-of-sample evidence is unstable. A negative or inconclusive result must be retained in the report rather than tuned away.
