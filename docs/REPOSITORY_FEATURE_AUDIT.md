# Repository feature audit

**Purpose:** inventory useful capabilities advertised or documented by the 17 registered repositories. This is a source-level triage, not proof that every feature is correct, causal, maintained, licensed for reuse, or suitable for SILENT-PATTERN-AI. No candidate has been removed.

## Feature inventory

| # | Repository | Useful capabilities found in current README/source review | Evidence / integration cautions |
|---:|---|---|---|
| 1 | [TA-Lib](https://github.com/TA-Lib/ta-lib) | 200+ technical indicators; candlestick recognition; batch and incremental streaming APIs; metadata-driven abstract API; multiple language bindings. | Strong candidate for optional indicator/candlestick adapters. Preserve BSD notices and verify Python wrapper parity. Streaming peek/update semantics are useful for separating forming from closed bars. |
| 2 | [OHLC Candlestick Patterns](https://github.com/przemyslawbak/OHLC_Candlestick_Patterns) | 40 bullish + 40 bearish candlestick patterns; continuation patterns; classical formations; Fibonacci patterns; bullish/bearish signal counts; weighted signal index; marked OHLCV output; pattern-effectiveness analysis; chart examples. | Current README reports MIT. C#/.NET 8 dependency makes direct Python integration costly; consider a separately isolated service or translate only after formula and licence review. Effectiveness analysis is not automatically a trade P&L backtest. |
| 3 | [TrendLib](https://github.com/GAIINAPP/TrendLib) | 328 indicators/patterns; chart, candlestick and harmonic patterns; volume, volatility, levels, statistics, cycle tools; batch and streaming parity; lookback metadata; Python DataFrame support; strict input errors. | README currently says Apache-2.0, despite earlier badge/discrepancy notes. Recheck exact LICENSE at integration time. Rust toolchain/build and platform support need assessment. Strong broad-feature reference. |
| 4 | [yfinance-ta-patterns](https://github.com/eminsk/yfinance-ta-patterns) | Multi-asset data loading and candle normalization; 61 TA-Lib candlestick patterns; heuristic confluence scoring using relative volume, RSI and divergence; automated ATR-based entry/stop/targets; pattern ranking; next-open long/short strategy backtesting; commissions/slippage; overfitting filters; CLI, dashboard and MCP interface. | README explicitly describes its confluence score as a deterministic heuristic, not win probability. Its bundled backtest claims require source audit and independent reproduction. yfinance is not an ideal canonical feed for every market. MIT badge observed; verify current licence. |
| 5 | [stock-pattern](https://github.com/BennyThadikaran/stock-pattern) | CLI chart-pattern scanner and plotting; classical and harmonic formations; detects candidates before breakout; configurable scans; separate backtest utility. | README says it detects patterns, not buy/sell signals. GPL-3.0 compatibility and pivot confirmation/look-ahead behaviour need review. |
| 6 | [pt-lib](https://github.com/tan-yang/pt-lib) | 28 patterns across 11 categories; H&S, double top/bottom, VCP, flags, triangles, trend lines, wedges, channels, multiple tops/bottoms, horizontal support/resistance and 10 harmonic variants; interactive/bulk/grouped CLI scans; backtesting with look-ahead/look-back periods. | GPL-3.0 noted in prior triage. Pivot-based confirmation delay and the meaning of look-ahead/look-back in its backtest must be inspected. |
| 7 | [TradingPatternScanner](https://github.com/white07S/TradingPatternScanner) | Head-and-shoulders and inverse patterns using rolling windows; Savitzky-Golay smoothing; Kalman filtering; wavelet denoising; confusion-matrix/accuracy analysis. | GitHub reports `NOASSERTION` and no root LICENSE file was found in the inspected snapshot. Do not reuse code without explicit permission. Its reported 73.5–84.5% accuracy is based on synthetic data, not independently verified live-market outcomes. |
| 8 | [Precise Patterns](https://github.com/BennyThadikaran/precise-patterns) | Event-bus architecture for pivot/pattern events; modular pivot and pattern detectors; chart output; intended live and historical scan workflows. | README describes the project as in progress and CSV storage as temporary/incomplete. GPL-3.0 noted in prior triage. Do not depend on incomplete storage or assume production readiness. |
| 9 | [Chart Pattern Backtester](https://github.com/juriok/chart-pattern-backtester) | Candidate registered for chart-pattern strategy evaluation. | Current GitHub README fetch returned 404. Feature set, licence and repository identity remain unverified; do not integrate until located and confirmed. |
| 10 | [HarmonicPatterns](https://github.com/djoffrey/HarmonicPatterns) | Nine harmonic families; completed-pattern and incomplete/predictive D-point scanning; configurable Fibonacci tolerance/strictness; K-line and pattern visualization; OKX example scanner. | MIT observed in prior review. Predictive patterns must remain DEVELOPING until D-point confirmation; inspect ZigZag repainting and pivot delay. |
| 11 | [Open Harmonics Pine](https://github.com/dr-lobo/open-harmonics-pine) | Harmonic indicator with pattern drawings, levels, alerts and entry/stop/target annotations; separate TradingView strategy script for Strategy Tester. | MPL-2.0. README says backtest results are hypothetical. Inspect Pine version, source attribution, repainting and whether indicator/strategy logic truly matches. |
| 12 | [Smart Money Concepts](https://github.com/gabrielkoerich/smart-money-concepts) | Streaming candle updates; bulk processing for backtests; BOS/CHoCH, order blocks, FVG, liquidity/sweep events; volume spikes/institutional volume; order-flow signals such as absorption, exhaustion, initiative and responsive activity. | TypeScript implementation. Licence needs recheck. Auto-update of current bars means adapter must distinguish provisional updates from final closed-bar events. |
| 13 | [SMC Zones Pine](https://github.com/allanninal/smc-zones-pine) | Order blocks, FVG, BOS/CHoCH, liquidity sweeps; session/timezone controls; alerts; documented non-repainting checks and closed-bar logic. | PolyForm Noncommercial 1.0.0 observed. Reference-only for this project unless a suitable commercial-use permission is obtained. Do not copy into a distributed product. |
| 14 | [QuantLab](https://github.com/sefaav/QuantLab) | YAML-configured vectorized strategy research; six reusable strategies (buy-and-hold, time-series/cross-sectional momentum, mean reversion, trend following, pairs trading); delayed execution; commission/spread/slippage; gross/net reporting; walk-forward validation; sensitivity, bootstrap, permutation and stress tests; Sharpe/Sortino/Calmar, drawdown, VaR/CVaR, exposure and HTML reports; CLI/dashboard. | MIT badge observed. README documents real Yahoo Finance/Binance historical experiments and negative as well as positive results. Still reproduce on our own chosen datasets and costs; strategy signal code can itself leak future data despite a shifted-return barrier. |
| 15 | [Daru Quant Research Framework](https://github.com/DaruFinance/quant-research-framework) | Strict no-look-ahead controls; walk-forward optimization; fees, slippage, funding and SL/TP; intrabar high/low checks; Monte Carlo and stationary bootstrap; DSR/PSR/MinTRL/MinBTL; PBO/CSCV; Python/Rust parity checks; crypto and FX examples. | Apache-2.0 badge observed. README explicitly limits tested markets and notes some Python-only modules lack Rust parity. Bundled strategies are engine fixtures, not proven alpha. |
| 16 | [Event-Driven Backtester](https://github.com/Jenak26/event-driven-backtester) | Event queue architecture; point-in-time data cursor; strategy plug-ins; portfolio/cash/position accounting; next-bar-open simulated fills; commission/slippage; held-out validation; 15-window walk-forward; pairs and cross-sectional momentum examples; tearsheets and sensitivity analysis. | MIT badge observed. README reports negative out-of-sample Sharpe after costs, an important cautionary example. Reproduce before relying on its claims. |

## Capabilities to build into SILENT-PATTERN-AI

### A. Detection and analysis
- Candlestick, classical chart, harmonic and SMC/ICT detector adapters.
- Indicators and context: trend, momentum, volatility, volume, statistics, pivots and levels.
- Streaming calculations with explicit `peek` (forming candle) versus `update` (closed candle) semantics.
- Pivot confirmation delay, developing/completed pattern distinction, and immutable confirmed-event history.
- Relative-volume, divergence and order-flow context as separate evidence fields.
- Pattern visualization metadata and chart annotations; do not make visualization itself a signal.

### B. Unified intelligence
- Normalize detector IDs, versions, parameters, source candles, timestamps and evidence.
- Score confluence transparently; heuristic scores must not be labelled probabilities.
- Deduplicate overlapping detections and avoid treating correlated indicators as independent votes.
- Expose confidence components, missing evidence, conflicts and invalidation rules.
- Generate entry/stop/target proposals only when a fully specified strategy or documented pattern rule supports them. Label proposed levels as research estimates.

### C. Strategy research and backtesting — now authorised for development
Build an independent, strategy-agnostic research engine rather than importing a backtester wholesale:
- Event-driven chronological market-data cursor and immutable point-in-time bar access.
- Strategy plug-in contract and signal-to-order lifecycle.
- Next-bar execution by default; explicit order types and fill rules.
- Portfolio, cash, positions, sizing, trade ledger and equity curve.
- Fees, spread, slippage, funding/borrow and market-specific constraints.
- Long/short, multi-asset and multi-timeframe support where the data model permits.
- Chronological train/validation/test splits, walk-forward optimization and untouched out-of-sample evaluation.
- Sensitivity, cost stress, bootstrap/permutation, Monte Carlo and overfitting diagnostics added in stages.
- Reports with gross/net results, trade count, exposure, turnover, expectancy, drawdown, Sharpe/Sortino, profit factor and uncertainty.
- Reproducible experiment configs, dataset hashes, strategy versions and full parameter-trial logs.

## Evidence and safety boundaries

- Synthetic tests verify software behaviour; they do not establish market accuracy.
- Historical pattern scans evaluate detector events; they are not automatically strategy backtests.
- Strategy backtests are simulations, not live performance.
- A README accuracy figure or equity curve is a claim until independently reproduced.
- Every result must state data source, market, timeframe, date range, sample size, costs, fill model, code version and limitations.
- Negative results are retained. Do not optimise only to improve the displayed result.
- No broker connection or live order execution is authorised by this feature audit.

## Current disposition

All 17 candidates remain in the register. This audit identifies capabilities worth implementing or researching; it does not approve wholesale code imports. The immediate engineering priority is to define the strategy engine contract and cost/fill semantics, then build a small tested vertical slice before adding advanced statistical modules.


## Pivot-point repository audit

The original 16-candidate audit does not identify a complete formula-based floor-trader pivot module. References to pivot highs/lows in pattern libraries refer to swing confirmation, not PP/R/S formula levels.

New candidate #17, QuanTAlib, explicitly documents Classic, Fibonacci, Camarilla, Woodie, DeMark and extended traditional pivot families, with a Python package and Apache-2.0 licence. It is the best direct technical candidate to evaluate for this Python project, but not yet approved or integrated. See `docs/PIVOT_POINT_RESEARCH.md`.

The mtdata-mcp repository documents a more complete read-only levels workflow: prior-completed-bar pivots, M15/H1/H4/D1 support/resistance, confluence and optional volume profile. It requires Windows + a running MT5 terminal and also contains live-order tools, so it is retained as a methodology reference only, not a runtime dependency. Bipins.Trading is another reference but uses C#/.NET.

The proposed multi-timeframe structure is D1/4H bias, H1 trend and levels, 15M setup confirmation, 5M entry refinement, with 2M/1M optional only if SILENT CORE supplies reliable data. Entry, TP1, TP2 and SL are generated from confirmed structure and opposing pivot/SR zones; missing or conflicting evidence produces WAIT, not invented levels.


## Phase 3 source and licence verification closure (2026-12-15)

The current source-tree snapshot was checked for all available repositories. Licence files were fetched and inspected where present. The verified findings and exact commit snapshots are recorded in `CANDIDATE_REGISTER.md`. Important corrections to the initial triage:

- TradingPatternScanner's inspected snapshot has no root LICENSE file and GitHub reports `NOASSERTION`; do not assume any reuse rights. Its synthetic-data accuracy figures are not real-market validation.
- Smart Money Concepts has tests and a TypeScript package tree, but no root licence file was found in the inspected repository tree; do not copy or redistribute its code without permission.
- SMC Zones Pine carries PolyForm Noncommercial 1.0.0.
- Candidate #9 still returns GitHub 404 and remains unverified.
- All other available candidates' current licence files were checked at the commit snapshots recorded in the register.

This closes source discovery, feature inventory, licence screening and initial disposition. It does not claim line-by-line algorithm verification for every detector, nor approve wholesale dependencies. Each detector still requires its own causal contract, tests and genuine-market replay before it can be relied upon.
