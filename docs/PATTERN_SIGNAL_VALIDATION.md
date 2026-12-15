# Pattern-to-signal integration gate

## Current state

No existing pattern family currently has a reproducible, strategy-level backtest
report in this repository. The event-driven simulator is a fill/portfolio
simulation engine; its unit tests validate mechanics, not detector profitability.
Detector unit tests and forward-return event studies are not strategy backtests.

## Eligibility contract

A pattern family may influence the directional signal only when its registered
record is a `STRATEGY_BACKTEST` with at least 30 closed trades, positive net
expectancy, profit factor >= 1.2, costs included, an out-of-sample evaluation,
and stable dataset/report identifiers. These are minimum research gates, not
proof of future profitability.

## Artificial event study

`evaluate_forward_events` is an artificial forward-return diagnostic with
round-trip cost deduction and non-overlapping event windows. It is explicitly
not an execution backtest and cannot qualify a pattern family. This distinction
prevents synthetic data from being misrepresented as market evidence.

## Signal and levels

The API's pattern signal aggregator ignores unvalidated families and returns
WAIT when none qualify, when data is stale/insufficient, or when directions
conflict. Entry, TP1, TP2 and SL must remain absent until a qualified pattern
also has confirmed structure/pivot geometry with valid risk/reward. Pivot
confluence is not inferred from pattern labels; until the API has a confirmed
prior-session pivot source, it must report WAIT for pivot-zone confirmation.

## Next evidence required

For each family, persist the strategy definition/version, dataset hash/provider,
symbol/timeframe/period, cost model, closed-trade count, in-sample and
out-of-sample metrics, drawdown, and report ID. Register only reports that pass
the gate above. No family is pre-approved by this change.


## Live evidence meter

The five-position meter is separate from strategy validation. Fresh closed-candle
pattern detections can move it provisionally before a creator-validated strategy
record is available. A pattern family contributes once (not once per repeated
instance), and a verified creator backtest record can increase its weight.
Confirmed swing-cluster support/resistance zones contribute when price is near
them. Same-direction pattern/pivot confluence strengthens the reading; opposing
evidence offsets it. Stale data or fewer than 20 closed candles forces WAIT.

The meter's small needle shake is a visual response cue around the evidence score;
the score itself changes only when the evidence payload changes. It is not random
price simulation. The meter never creates an Entry, TP1, TP2 or SL by itself.
