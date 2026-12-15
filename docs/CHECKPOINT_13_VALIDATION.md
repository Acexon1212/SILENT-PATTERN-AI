# Checkpoint 13 — walk-forward, out-of-sample and robustness diagnostics

## Scope

This checkpoint adds reusable validation primitives only. It does not fetch data,
generate strategy signals, execute simulated orders, or run a historical strategy
backtest. The caller must provide the sample count or already-computed return
observations.

## Implemented

- Chronological holdout split with a caller-selected final untouched test fraction
  and explicit embargo gap.
- Expanding and rolling walk-forward folds with half-open index ranges, fixed-size
  non-overlapping test windows, and explicit embargo bars.
- Seeded percentile bootstrap confidence interval for the mean of supplied
  observations.
- Seeded Monte Carlo resampling of supplied period returns, reporting terminal
  equity percentiles and maximum-drawdown percentiles.
- Input validation for finite observations, positive starting equity, valid
  fractions, sample capacity, deterministic seeds and non-overlapping test folds.

## Interpretation and controls

- Training data always precedes its test block. Embargo samples are excluded from
  both the end of training and the start of the test block.
- A walk-forward test block becomes historical training data only in a later fold,
  matching chronological re-estimation. Test blocks do not overlap.
- The final holdout must remain untouched until model/strategy choices are frozen.
  Repeatedly inspecting it turns it into validation data and invalidates the
  untouched-test claim.
- Bootstrap intervals quantify sampling uncertainty under the resampling scheme;
  they do not correct selection bias, multiple testing, look-ahead, poor data or
  non-stationarity.
- The Monte Carlo routine assumes IID resampling of the supplied period returns.
  It cannot preserve serial dependence, volatility clustering, regime shifts,
  market impact, liquidity, or costs omitted from those returns. Its percentiles
  are scenario summaries, not forecasts or guaranteed loss bounds.
- Every result must remain attached to its original dataset fingerprint, strategy
  version, code revision, cost assumptions, split/fold definition and random seed.
  Negative and inconclusive outcomes must be retained.

## Verification boundary

The unit tests use deterministic numeric fixtures to verify split boundaries,
no-overlap rules, reproducibility and input validation. They are software tests,
not a market experiment. No historical strategy backtest, live trading, broker
execution, predictive-accuracy claim or profitability claim is performed by this
checkpoint.

## Deferred

- Genuine SILENT CORE historical dataset quality acceptance and market evaluation
  remain separate prerequisites.
- Deflated Sharpe Ratio, Probability of Backtest Overfitting, combinatorial
  symmetric cross-validation, parameter-sensitivity surfaces and multi-strategy
  multiple-testing correction require a documented experiment protocol and
  independently audited inputs before being added.


## CI verification

GitHub Actions run #274 succeeded on commit
`6ee386bbbf2478892c4e80409ece60d1c4aa7d70`: **186 tests passed** and Ruff
reported **All checks passed**. The tests are controlled software fixtures only.
No genuine historical strategy backtest or profitability experiment was run.
