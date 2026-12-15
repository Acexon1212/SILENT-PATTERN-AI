# Candidate register

**Status legend:** REGISTERED = selected for investigation only; not approved, integrated, or independently validated.

| # | Candidate | Area | Initial disposition | Key verification required |
|---:|---|---|---|---|
| 1 | [TA-Lib](https://github.com/TA-Lib/ta-lib) | Indicators and candlestick functions | REGISTERED | Exact licence, build/runtime compatibility, function parity; calculation tests are not profitability tests. |
| 2 | [OHLC Candlestick Patterns](https://github.com/przemyslawbak/OHLC_Candlestick_Patterns) | Candlestick and classical patterns | REGISTERED | Recheck licence; audit historical effectiveness methodology and .NET 8 integration cost. |
| 3 | [TrendLib](https://github.com/GAIINAPP/TrendLib) | Indicators and patterns | REGISTERED | Resolve README/licence-file discrepancy; audit Rust/Python interface and detector behaviour. |
| 4 | [yfinance-ta-patterns](https://github.com/eminsk/yfinance-ta-patterns) | Candlesticks and backtesting | REGISTERED | Reproduce results independently; inspect data sourcing, next-open fills, costs and score calibration. |
| 5 | [stock-pattern](https://github.com/BennyThadikaran/stock-pattern) | Classical and harmonic patterns | REGISTERED | GPL-3.0 compatibility; distinguish scan/lookahead from executable strategy testing. |
| 6 | [pt-lib](https://github.com/tan-yang/pt-lib) | Classical and harmonic patterns | REGISTERED | GPL-3.0 compatibility; inspect pivots, confirmation delay and look-ahead assumptions. |
| 7 | [TradingPatternScanner](https://github.com/white07S/TradingPatternScanner) | Classical chart patterns | REVIEW REQUIRED | Reported 73.5–84.5% accuracy is on synthetic data; real-market, cost-aware validation required. |
| 8 | [Precise Patterns](https://github.com/BennyThadikaran/precise-patterns) | Pattern infrastructure | REVIEW REQUIRED | Work-in-progress status and GPL-3.0; assess completeness before use. |
| 9 | [Chart Pattern Backtester](https://github.com/juriok/chart-pattern-backtester) | Backtesting | UNVERIFIED SOURCE | Prior README and licence requests returned 404; confirm repository identity and availability. |
| 10 | [HarmonicPatterns](https://github.com/djoffrey/HarmonicPatterns) | Harmonic patterns | REGISTERED | MIT licence was observed in prior review; recheck current source, TA-Lib dependency and repaint behaviour. |
| 11 | [Open Harmonics Pine](https://github.com/dr-lobo/open-harmonics-pine) | Harmonic patterns | REGISTERED | MPL-2.0 review; independently reproduce TradingView strategy results and inspect repainting. |
| 12 | [Smart Money Concepts](https://github.com/gabrielkoerich/smart-money-concepts) | SMC/ICT | REGISTERED | Recheck licence; test BOS/CHoCH, order blocks, FVG and liquidity logic on closed bars. |
| 13 | [SMC Zones](https://github.com/allanninal/smc-zones-pine) | SMC/ICT reference | REFERENCE ONLY PENDING PERMISSION | PolyForm Noncommercial was observed; do not incorporate into commercial/distributed code without permission. Claimed parity tests are not profitability evidence. |
| 14 | [QuantLab](https://github.com/sefaav/QuantLab) | Research and backtesting | REGISTERED | Audit implementation of walk-forward, costs, bootstrap/permutation and data leakage controls. |
| 15 | [Daru Quant Research Framework](https://github.com/DaruFinance/quant-research-framework) | Research and validation | REGISTERED | Audit no-look-ahead, OOS, PBO/CSCV and statistical metrics; confirm dependency/licence compatibility. |
| 16 | [Event-Driven Backtester](https://github.com/Jenak26/event-driven-backtester) | Event-driven validation | REGISTERED | Reproduce tests and reported negative OOS result; validate execution/cost assumptions. |

## Selection rules

No candidate becomes an approved dependency merely because it is registered. Each must pass:
1. Source and licence verification against the current repository.
2. Dependency, runtime and security review.
3. Closed-candle and no-future-data audit.
4. Reproducible tests on real market data.
5. Independent cost-aware out-of-sample validation for any profitability claim.

A tool may be used as a research reference without being copied into the project. Restrictive licences must be respected.
