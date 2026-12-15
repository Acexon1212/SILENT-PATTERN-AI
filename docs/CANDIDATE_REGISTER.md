# Candidate register

**Status legend:** REGISTERED = retained for investigation; it does not imply approval, complete validation, or production readiness.

| # | Candidate | Area | Current disposition | Key verification required |
|---:|---|---|---|---|
| 1 | [TA-Lib](https://github.com/TA-Lib/ta-lib) | Indicators and candlestick functions | SOURCE AUDITED; OPTIONAL CDLENGULFING ADAPTER ADDED | Verify installed Python wrapper parity and real-market replay; BSD notices must be preserved where applicable. |
| 2 | [OHLC Candlestick Patterns](https://github.com/przemyslawbak/OHLC_Candlestick_Patterns) | Candlestick and classical patterns | REGISTERED | Recheck licence; audit historical effectiveness methodology and .NET 8 integration cost. |
| 3 | [TrendLib](https://github.com/GAIINAPP/TrendLib) | Indicators and patterns | REGISTERED | Resolve README/licence-file discrepancy; audit Rust/Python interface and detector behaviour. |
| 4 | [yfinance-ta-patterns](https://github.com/eminsk/yfinance-ta-patterns) | Candlesticks and backtesting | REGISTERED; NOT SELECTED FOR FIRST ADAPTER | It bundles pattern scanning with strategy backtesting/ranking; keep those features out of current scope and inspect its detector code separately if reconsidered. |
| 5 | [stock-pattern](https://github.com/BennyThadikaran/stock-pattern) | Classical and harmonic patterns | REGISTERED | GPL-3.0 compatibility; distinguish scan/lookahead from executable strategy testing. |
| 6 | [pt-lib](https://github.com/tan-yang/pt-lib) | Classical and harmonic patterns | REGISTERED | GPL-3.0 compatibility; inspect pivots, confirmation delay and look-ahead assumptions. |
| 7 | [TradingPatternScanner](https://github.com/white07S/TradingPatternScanner) | Classical chart patterns | REVIEW REQUIRED | Reported 73.5–84.5% accuracy is on synthetic data; real-market validation required. |
| 8 | [Precise Patterns](https://github.com/BennyThadikaran/precise-patterns) | Pattern infrastructure | REVIEW REQUIRED | Work-in-progress status and GPL-3.0; assess completeness before use. |
| 9 | [Chart Pattern Backtester](https://github.com/juriok/chart-pattern-backtester) | Backtesting | UNVERIFIED SOURCE | Prior README and licence requests returned 404; confirm repository identity and availability. |
| 10 | [HarmonicPatterns](https://github.com/djoffrey/HarmonicPatterns) | Harmonic patterns | REGISTERED | MIT licence was observed in prior review; recheck current source, TA-Lib dependency and repaint behaviour. |
| 11 | [Open Harmonics Pine](https://github.com/dr-lobo/open-harmonics-pine) | Harmonic patterns | REGISTERED | MPL-2.0 review; independently inspect repainting and confirmation rules. |
| 12 | [Smart Money Concepts](https://github.com/gabrielkoerich/smart-money-concepts) | SMC/ICT | REGISTERED | Recheck licence; test BOS/CHoCH, order blocks, FVG and liquidity logic on closed bars. |
| 13 | [SMC Zones](https://github.com/allanninal/smc-zones-pine) | SMC/ICT reference | REFERENCE ONLY PENDING PERMISSION | PolyForm Noncommercial was observed; do not incorporate into distributed code without permission. |
| 14 | [QuantLab](https://github.com/sefaav/QuantLab) | Research and backtesting | REGISTERED | Audit framework internals only if needed; not part of current detector implementation. |
| 15 | [Daru Quant Research Framework](https://github.com/DaruFinance/quant-research-framework) | Research and validation | REGISTERED | Audit no-look-ahead and statistical methods only if needed; not part of current detector implementation. |
| 16 | [Event-Driven Backtester](https://github.com/Jenak26/event-driven-backtester) | Event-driven validation | REGISTERED | Retained in register; no strategy execution/P&L testing in current project scope. |

## Selection rules

No candidate becomes an approved dependency merely because it is registered. Each must pass:
1. Current source and licence verification.
2. Dependency, runtime and security review.
3. Closed-candle and no-future-data audit.
4. Reproducible detector tests on genuine market data.
5. Independent cost-aware out-of-sample validation only if a profitability claim is ever proposed and explicitly approved.

A tool may be used as a research reference without copying its source. Restrictive licences must be respected. No candidate has been removed from the register.


## Additional candidate #17 — pivot points

| # | Candidate | Area | Current disposition | Key verification required |
|---:|---|---|---|---|
| 17 | [QuanTAlib](https://github.com/mihakralj/QuanTAlib) | Classic, Fibonacci, Camarilla, Woodie, DeMark and extended pivot-point indicators | RESEARCH REFERENCE ONLY; NOT A RUNTIME DEPENDENCY | Apache-2.0; audited Python wrappers return PP only while native C# exposes full levels. Formulas used as reference for our native implementation; no runtime dependency. |

Research references (not approved runtime dependencies):
- [mtdata-mcp](https://github.com/emerzon/mtdata-mcp): strong documented pivot + MTF S/R + confluence workflow and as-of support, but Windows/MT5 dependent and includes live order-placement tools; reference its read-only level methodology only.
- [Bipins.Trading](https://github.com/bipindra/Bipins.Trading): pivot families plus ATR sizing and strategy engine, but C#/.NET; secondary reference only.


QuanTAlib API audit: its Python reversal wrappers expose single-series PP outputs for the pivot families. Full R/S properties are exposed by the C# classes, but integrating the Python package only for PP would not meet our seven/nine-level requirement. SILENT-PATTERN-AI therefore implements the audited formulas natively and keeps QuanTAlib as a formula/reference candidate.
