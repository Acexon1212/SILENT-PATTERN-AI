# SILENT PATTERN AI

A research-first, multi-market pattern recognition and quantitative strategy research platform.

**Current operating scope:** research and simulation only. No broker connection, live order placement, or automated execution.

## Web application

The former standalone web interface now redirects to [SILENT CORE Signal Intelligence](https://acexon1212.github.io/SILENT-CORE/?module=patterns). SILENT CORE owns the market terminal, symbol catalogue, authentication and private closed-candle archive. This repository remains the specialist Python detector, research and API service consumed by that integrated workspace; it is not a second market terminal.

## What the platform is building

- Pattern recognition: candlestick, classical chart, harmonic and SMC/ICT detectors.
- Technical context: indicators, trend, momentum, volatility, volume, levels and order-flow evidence.
- Unified intelligence: normalized evidence, provenance, deduplication, transparent confluence and conflict handling.
- Detector verification: closed-candle chronological replay with no future-data access.
- Pivot research: native Classic, Fibonacci, Camarilla, Woodie and DeMark levels, plus explicit completed daily/weekly session aggregation.
- Strategy research: a separate event-driven backtesting engine with next-bar fills, portfolio accounting, realistic costs, walk-forward and out-of-sample evaluation.
- Research reports: data provenance, assumptions, limitations, negative results and uncertainty.

## Signal states

| State | Meaning |
|---|---|
| `CONFIRMED` | Detector-specific confirmation rules have been met using closed data. This does not mean profitable. |
| `DEVELOPING` | A candidate is forming but confirmation rules are not yet met. |
| `INVALIDATED` | The candidate's invalidation condition has occurred. |
| `UNVERIFIED` | Evidence, data quality, or detector validation is insufficient. |

## Research boundaries

- A detected pattern is not a trade recommendation or proof of an edge.
- Detector replay and strategy backtesting are separate systems and separate claims.
- Backtests are simulations, not live performance.
- Use genuine, traceable market data for market conclusions; synthetic fixtures are for software tests.
- Never use future candles; account for pivot confirmation delay and next-bar execution.
- Include fees, spread, slippage and funding/borrow where relevant.
- Preserve negative and inconclusive results; report sample sizes and uncertainty.
- No broker connection or live execution in the current scope.

## Repository research

All 17 candidate repositories remain registered. The Phase 3 source/feature/licence screening is complete for the documented public repository snapshots; see [docs/CANDIDATE_REGISTER.md](docs/CANDIDATE_REGISTER.md) for the exact dispositions. Their features and integration cautions are inventoried in [docs/REPOSITORY_FEATURE_AUDIT.md](docs/REPOSITORY_FEATURE_AUDIT.md). Registration is not approval to copy source code. Review licences, dependencies, maintenance, causal behaviour and tests before integration.

See [docs/ROADMAP.md](docs/ROADMAP.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/VALIDATION_PROTOCOL.md](docs/VALIDATION_PROTOCOL.md), and [docs/INTEGRATION_STATUS.md](docs/INTEGRATION_STATUS.md).

## Development

Requires Python 3.11+.

```bash
python -m pip install -e ".[dev]"
pytest
ruff check .
```

Optional TA-Lib adapter:

```bash
python -m pip install -e ".[talib,dev]"
```

The strategy backtesting engine is a planned research subsystem; do not interpret the existing decision/cost primitives or detector replay harness as a completed backtester.
