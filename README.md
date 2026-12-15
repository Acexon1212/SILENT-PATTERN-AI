# SILENT PATTERN AI

A research-first, multi-market pattern recognition and validation platform.

**Current scope:** research and paper analysis only. No broker connection, order placement, or live automated execution.

## Principles

- Use verified OHLCV data and explicit candle-close timestamps.
- Never use future candles to confirm a historical signal.
- Separate pattern detection from strategy profitability.
- Treat pattern outputs as evidence, not guaranteed predictions.
- Apply fees, spread, slippage, and funding where relevant in backtests.
- Keep unverified algorithms out of production signal ranking.
- Preserve provenance: every result should identify its detector, version, timeframe, and source bars.

## Signal states

| State | Meaning |
|---|---|
| `CONFIRMED` | Detector-specific confirmation rules have been met using closed data. This does not mean profitable. |
| `DEVELOPING` | A candidate is forming but confirmation rules are not yet met. |
| `INVALIDATED` | The candidate's invalidation condition has occurred. |
| `UNVERIFIED` | Evidence, data quality, or detector validation is insufficient. |

## Repository status

The repository contains the shared foundation, a native two-candle bullish/bearish engulfing detector, and a causal historical detector replay harness. The detector emits pattern evidence only; it does not create trade entries or claim profitability.

The 16 external research candidates remain registered for investigation in [docs/CANDIDATE_REGISTER.md](docs/CANDIDATE_REGISTER.md). Candidate registration is not approval or integration. The native detector is independently implemented and does not copy third-party code.

See [docs/ROADMAP.md](docs/ROADMAP.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), and [docs/HISTORICAL_REPLAY_PROTOCOL.md](docs/HISTORICAL_REPLAY_PROTOCOL.md).

## Development

Requires Python 3.11+.

```bash
python -m pip install -e ".[dev]"
pytest
ruff check .
```

## Safety and limitations

This project is not financial advice. It does not promise accuracy or profitability. No detector should be promoted based only on synthetic data, indicator calculation tests, in-sample results, or a repository author's claimed win rate. Real-market, cost-aware, out-of-sample validation is required.
