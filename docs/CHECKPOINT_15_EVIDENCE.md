# Checkpoint 15 — independent evidence confluence

## Implemented vertical slice

`src/silent_pattern_ai/evidence_confluence.py` adds a point-in-time aggregator for
confirmed evidence. Every record carries a detector, family, symbol, timeframe,
observation timestamp, direction and caller-defined `independence_group`.

The aggregator:
- accepts only confirmed evidence observed no later than the requested cutoff;
- rejects mismatched symbols, invalid directions/statuses and naive timestamps;
- deduplicates identical evidence IDs and rejects conflicting reuse;
- counts each independence group at most once;
- excludes a group from directional voting if that group contains both bullish
  and bearish evidence;
- reports neutral groups separately;
- returns ALIGNED, CONFLICT or WAIT without a numeric score or probability.

## Independence contract

The caller must assign related/correlated evidence to the same independence group.
For example, multiple moving-average and MACD derivatives that reflect the same
trend input should not be counted as independent confirmations. The module does
not infer statistical independence from detector names. Group definitions require
methodological review and later genuine-market validation.

## Explicitly not implemented or claimed

- No numeric confidence, probability, strength ranking or predictive accuracy.
- No automatic conversion of descriptive detector labels into directional votes.
- No automatic Entry, TP1, TP2 or SL generation.
- No historical strategy backtest or genuine-market detector evaluation.
- No broker connection or order execution.

Existing `trade_plan.py` remains the only plan assembler. It accepts confirmed,
timestamped upstream price evidence and returns WAIT when required levels or
multi-timeframe alignment are absent. This new module does not fabricate those
levels or bypass that gate.

Controlled tests validate software rules only; they do not establish market
effectiveness. Ranking and price-proposal calibration remain gated on checkpoint 17.
