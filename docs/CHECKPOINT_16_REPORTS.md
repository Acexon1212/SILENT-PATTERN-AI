# Checkpoint 16 — research report export contract

## First vertical slice

The first Checkpoint 16 deliverable is a deterministic report contract in
`src/silent_pattern_ai/research_report.py`.

It converts one or more `LiveScanResult` records for the same symbol/timeframe
into a portable report with:

- Market, timeframe, cutoff, last closed candle and report-generation timestamps.
- Provider/feed provenance when all supplied results agree; mixed provenance is
  shown as unavailable rather than silently merged.
- Candle-context size, scanner status, detector evidence and detector issues.
- Confirmed evidence identity/version, observed timestamp, evidence details and
  detector-specific limitations.
- Optional Entry/TP1/TP2/Stop Loss fields only when upstream evidence already
  supplies them. Missing values remain null / “Not supplied”.
- JSON and Markdown exports.
- Explicit warnings and research boundaries.

## Deliberate exclusions

This slice does not:
- fetch candles or connect to Supabase;
- create a browser UI, chart, or hosted dashboard;
- generate new detector signals;
- calculate a confidence score, probability or ranking;
- create price levels;
- run detector replay or strategy backtesting;
- claim predictive accuracy or profitability;
- place or simulate broker orders.

The report is a faithful presentation layer over scanner outputs, not a second
analysis engine. It preserves negative, partial and inconclusive states.

## Verification

The report tests validate JSON/Markdown serialization, missing-level handling,
series consistency, duplicate issue suppression, and partial-state propagation.
These are controlled software tests, not market-performance evidence.
