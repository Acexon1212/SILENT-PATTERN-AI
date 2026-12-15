# Candidate register

**Status legend:** REGISTERED = retained for investigation; it does not imply approval, complete validation, or production readiness.

| # | Candidate | Area | Current disposition | Key verification required |
|---:|---|---|---|---|
| 1 | [TA-Lib](https://github.com/TA-Lib/ta-lib) | Indicators and candlestick functions | SOURCE AUDITED; OPTIONAL CDLENGULFING ADAPTER ADDED | Verify installed Python wrapper parity and real-market replay; BSD notices must be preserved where applicable. |
| 2 | [OHLC Candlestick Patterns](https://github.com/przemyslawbak/OHLC_Candlestick_Patterns) | Candlestick and classical patterns | MIT VERIFIED; REFERENCE ONLY | Audit historical effectiveness methodology; .NET 8 integration cost makes direct Python reuse unattractive. |
| 3 | [TrendLib](https://github.com/GAIINAPP/TrendLib) | Indicators and patterns | APACHE-2.0 VERIFIED; REFERENCE ONLY | Audit Rust/Python interface, platform support and detector behaviour before adoption. |
| 4 | [yfinance-ta-patterns](https://github.com/eminsk/yfinance-ta-patterns) | Candlesticks and backtesting | REGISTERED; NOT SELECTED FOR FIRST ADAPTER | It bundles pattern scanning with strategy backtesting/ranking; keep those features out of current scope and inspect its detector code separately if reconsidered. |
| 5 | [stock-pattern](https://github.com/BennyThadikaran/stock-pattern) | Classical and harmonic patterns | REGISTERED | GPL-3.0 compatibility; distinguish scan/lookahead from executable strategy testing. |
| 6 | [pt-lib](https://github.com/tan-yang/pt-lib) | Classical and harmonic patterns | REGISTERED | GPL-3.0 compatibility; inspect pivots, confirmation delay and look-ahead assumptions. |
| 7 | [TradingPatternScanner](https://github.com/white07S/TradingPatternScanner) | Classical chart patterns | NO ROOT LICENCE FILE FOUND; NO CODE REUSE | GitHub reports NOASSERTION and the root LICENSE path is absent in the inspected snapshot. Accuracy figures are synthetic-data claims only; obtain explicit permission before reuse. |
| 8 | [Precise Patterns](https://github.com/BennyThadikaran/precise-patterns) | Pattern infrastructure | REVIEW REQUIRED | Work-in-progress status and GPL-3.0; assess completeness before use. |
| 9 | [Chart Pattern Backtester](https://github.com/juriok/chart-pattern-backtester) | Backtesting | UNVERIFIED SOURCE | Prior README and licence requests returned 404; confirm repository identity and availability. |
| 10 | [HarmonicPatterns](https://github.com/djoffrey/HarmonicPatterns) | Harmonic patterns | MIT VERIFIED; REFERENCE ONLY | Inspect TA-Lib dependency, ZigZag repaint behaviour and D-point confirmation before adapter approval. |
| 11 | [Open Harmonics Pine](https://github.com/dr-lobo/open-harmonics-pine) | Harmonic patterns | REGISTERED | MPL-2.0 review; independently inspect repainting and confirmation rules. |
| 12 | [Smart Money Concepts](https://github.com/gabrielkoerich/smart-money-concepts) | SMC/ICT | NO ROOT LICENCE FOUND; NO CODE REUSE | Obtain explicit permission/licence before reuse; test BOS/CHoCH, order blocks, FVG and liquidity logic on closed bars. |
| 13 | [SMC Zones](https://github.com/allanninal/smc-zones-pine) | SMC/ICT reference | REFERENCE ONLY PENDING PERMISSION | PolyForm Noncommercial was observed; do not incorporate into distributed code without permission. |
| 14 | [QuantLab](https://github.com/sefaav/QuantLab) | Research and backtesting | MIT VERIFIED; REFERENCE ONLY | Reproduce its experiment and execution assumptions before using its methods. |
| 15 | [Daru Quant Research Framework](https://github.com/DaruFinance/quant-research-framework) | Research and validation | APACHE-2.0 VERIFIED; REFERENCE ONLY | Reproduce no-look-ahead and statistical methods before use. |
| 16 | [Event-Driven Backtester](https://github.com/Jenak26/event-driven-backtester) | Event-driven validation | MIT VERIFIED; REFERENCE ONLY | Reproduce point-in-time cursor, fill, costs and out-of-sample semantics before use. |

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


## Phase 3 source-audit closure — snapshot 2026-12-15

The current public-source screening pass is complete for the candidate set below. Repository tree snapshots were inspected at the listed commit IDs; licence files were read where present. This closes candidate discovery, feature inventory, licence triage and initial integration disposition. It does **not** mean every algorithm has been independently validated or that every candidate is safe to copy.

| # | Candidate | Audited source snapshot | Licence finding | Final Phase 3 disposition |
|---:|---|---|---|---|
| 1 | TA-Lib | `TA-Lib/ta-lib@d1af685` | BSD-style licence verified | Keep optional TA-Lib adapter; retain attribution; parity and real-market validation remain separate gates. |
| 2 | OHLC Candlestick Patterns | `przemyslawbak/OHLC_Candlestick_Patterns@12a5ed2` | MIT verified | Reference only; C#/.NET 8 integration cost; no code copied. |
| 3 | TrendLib | `GAIINAPP/TrendLib@6372088` | Apache-2.0 verified | Reference only; Rust/Python interface and platform/runtime review required before adoption. |
| 4 | yfinance-ta-patterns | `eminsk/yfinance-ta-patterns@67603a1` | MIT verified | Reference only; bundled Yahoo data and strategy backtest are not the SILENT CORE data path; heuristic score is not probability. |
| 5 | stock-pattern | `BennyThadikaran/stock-pattern@85c710d` | GPL-3.0 verified | Reference only; copyleft compatibility and pivot/look-ahead semantics prevent direct reuse without a separate approval. |
| 6 | pt-lib | `tan-yang/pt-lib@0e6b590` | GPL-3.0 verified | Reference only; same copyleft gate; pivot delay and look-ahead need independent review. |
| 7 | TradingPatternScanner | `white07S/TradingPatternScanner@57e5396` | No root LICENSE file found; GitHub API reports `NOASSERTION` | No code reuse without explicit permission. Reported accuracy is synthetic-data evidence, not market validation. |
| 8 | Precise Patterns | `BennyThadikaran/precise-patterns@e92e10c` | GPL-3.0 verified | Reference only; WIP/storage limitations and copyleft gate. |
| 9 | Chart Pattern Backtester | unavailable | Unverified | Retain in register; GitHub tree endpoint returns 404. No features, licence or tests are claimed verified. |
| 10 | HarmonicPatterns | `djoffrey/HarmonicPatterns@1e0cd81` | MIT verified | Research reference; harmonic/ZigZag repaint and D-point confirmation must be independently tested before adapter approval. |
| 11 | Open Harmonics Pine | `dr-lobo/open-harmonics-pine@ab17e72` | MPL-2.0 verified | Pine reference only; source attribution and file-level MPL obligations must be reviewed before any adaptation. |
| 12 | Smart Money Concepts | `gabrielkoerich/smart-money-concepts@fba2d8d` | No root licence file found in inspected tree | No code reuse; default copyright applies unless owner grants permission. TypeScript tests exist, but tests do not replace a licence. |
| 13 | SMC Zones Pine | `allanninal/smc-zones-pine@f8f37a9` | PolyForm Noncommercial 1.0.0 verified | Noncommercial reference only; no code reuse in a commercial product without separate permission. |
| 14 | QuantLab | `sefaav/QuantLab@b934bb1` | MIT verified | Quantitative-research reference; do not import wholesale. Its own experiments and metrics require independent reproduction. |
| 15 | Daru Quant Research Framework | `DaruFinance/quant-research-framework@9418295` | Apache-2.0 verified | Quantitative-research reference; module/market scope and Python/Rust parity require reproduction before adoption. |
| 16 | Event-Driven Backtester | `Jenak26/event-driven-backtester@857136d` | MIT verified | Event-driven research reference; reproduce fill, cursor and out-of-sample semantics before any use. |
| 17 | QuanTAlib | `mihakralj/QuanTAlib@c6ffb9f` | Apache-2.0 verified | Pivot formula/API reference only; no runtime dependency because the audited Python wrappers did not expose the full support/resistance level set required. |

### Phase 3 selection decision

- **Retained:** all 17 candidates; none removed.
- **Current optional adapter:** TA-Lib candlestick adapter only, still subject to installed-wrapper parity and real closed-market data tests.
- **Native implementation:** pivot formulas are implemented in this repository using the audited QuanTAlib formulas as a reference; no QuanTAlib runtime dependency.
- **Not approved for code reuse:** GPL-3.0, CC BY-NC-SA, PolyForm Noncommercial, MPL-2.0, and the no-licence Smart Money Concepts source unless the exact legal/permission requirements are separately satisfied.
- **Unavailable:** candidate #9 remains registered but cannot be technically or legally assessed until a valid repository is identified.
- **No candidate's reported accuracy, strategy return or README claim is treated as independently proven by this audit.** Synthetic test results are not market evidence.

Phase 3 is complete as a research and candidate-selection checkpoint. Algorithm-specific causality, parity and genuine-market validation remain implementation/test gates in later detector and validation checkpoints.
