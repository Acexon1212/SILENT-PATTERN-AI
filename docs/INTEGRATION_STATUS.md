# Integration status

This document distinguishes feature research, source integration, detector verification and strategy performance testing. A candidate's advertised feature is not treated as independently validated.

## Current platform components

| Component | Implementation state | Verification state |
|---|---|---|
| Shared models and detector contracts | Implemented | Prior CI tests passed; recheck latest head |
| Candle integrity and confirmation boundaries | Implemented | Prior unit tests passed |
| Native two-candle body-engulfing detector | Implemented | Prior unit tests passed; genuine-market replay pending |
| Optional TA-Lib `CDLENGULFING` adapter | Implemented | Optional dependency/runtime parity and latest CI verification pending |
| Chronological detector replay | Implemented | Controlled-candle tests passed in prior CI; genuine-market replay pending |
| Strategy backtesting engine | Not yet implemented as a complete engine | Design/contract is next checkpoint |
| Walk-forward and robustness analysis | Not yet implemented | Planned after minimal engine |
| Unified confluence/ranking | Not yet implemented | Pending detector coverage and evidence schema |

## Candidate feature research

The feature audit for all 16 registered repositories is in [REPOSITORY_FEATURE_AUDIT.md](REPOSITORY_FEATURE_AUDIT.md). All 16 remain retained. No candidate has been wholesale copied or approved solely from its README.

Highlights worth engineering selectively:
- TA-Lib and TrendLib: indicator breadth and incremental streaming calculations.
- OHLC Candlestick Patterns and yfinance-ta-patterns: broad pattern catalogues, signal summaries and confluence/level ideas.
- stock-pattern and pt-lib: classical, harmonic and support/resistance scanning.
- TradingPatternScanner: alternative smoothing/denoising approaches; synthetic accuracy claims remain unverified.
- HarmonicPatterns and Open Harmonics: completed and developing harmonic patterns, visual levels and alert/strategy separation.
- Smart Money Concepts and SMC Zones: structure, liquidity, order blocks, gaps, volume and order-flow concepts; licensing restrictions apply to SMC Zones.
- QuantLab, Daru and Event-Driven Backtester: cost-aware simulation, strategy plug-ins, walk-forward, robustness, portfolio accounting and overfitting controls.

## Strategy backtesting scope

The user has authorised adding strategy backtesting capabilities found in the registered repositories. This is now an explicit project workstream, separate from detector replay.

The first implementation must define and test:
1. Point-in-time market-data access and chronological event loop.
2. Strategy plug-in contract and signal timing.
3. Next-bar execution/fill semantics (no same-bar hindsight fills).
4. Order, cash, position, portfolio and trade-ledger lifecycle.
5. Fees, spread and slippage; funding/borrow where relevant.
6. Gross/net returns and risk metrics with full experiment provenance.

Later milestones add chronological train/validation/test, walk-forward, sensitivity, bootstrap/permutation, Monte Carlo and overfitting diagnostics. Backtest outputs must be labelled simulated and conditional. No live execution is included.

## Candidate dispositions

All 16 candidates remain registered:
1. TA-Lib — optional adapter implemented; runtime parity pending.
2. OHLC Candlestick Patterns — not integrated; C#/.NET and licence review.
3. TrendLib — not integrated; broad Rust/Python toolkit, licence/build audit.
4. yfinance-ta-patterns — not integrated; bundled scanner/backtest requires independent code audit.
5. stock-pattern — not integrated; GPL and pivot causality review.
6. pt-lib — not integrated; GPL and pivot/look-ahead review.
7. TradingPatternScanner — not integrated; synthetic-only reported accuracy.
8. Precise Patterns — not integrated; work-in-progress and GPL review.
9. Chart Pattern Backtester — source currently unverified (README request 404).
10. HarmonicPatterns — not integrated; ZigZag/repaint and confirmation audit.
11. Open Harmonics Pine — not integrated; MPL and hypothetical strategy results.
12. Smart Money Concepts — not integrated; TypeScript adapter and licence audit.
13. SMC Zones — reference only; PolyForm Noncommercial restriction.
14. QuantLab — not integrated; strong backtesting feature reference, reproduce claims.
15. Daru Quant Research Framework — not integrated; strong WFO/robustness reference, audit scope limits.
16. Event-Driven Backtester — not integrated; event-driven design reference, reproduce negative OOS example.

## Evidence rule

Controlled unit tests establish code behaviour, not market accuracy. Synthetic tests, historical pattern scans and strategy backtests are distinct evidence classes. Never claim market validation or profitability until the relevant independent tests have actually been run on traceable data.
