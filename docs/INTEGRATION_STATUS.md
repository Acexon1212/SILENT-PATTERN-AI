# Integration status

No third-party candidate has been copied into the codebase or enabled as a detector. The first detector is a native, independently implemented two-candle engulfing recognizer; it is not an integration of any registered external candidate.

| Candidate | Source/licence audit | Causal/repaint audit | Independent performance validation | Integration |
|---|---|---|---|---|
| TA-Lib | Initial triage only | Pending | Pending | Not integrated |
| OHLC Candlestick Patterns | Initial triage only | Pending | Pending | Not integrated |
| TrendLib | Licence discrepancy to resolve | Pending | Pending | Not integrated |
| yfinance-ta-patterns | Initial triage only | Pending | Pending | Not integrated |
| stock-pattern | GPL-3.0 noted | Pending | Pending | Not integrated |
| pt-lib | GPL-3.0 noted | Pending | Pending | Not integrated |
| TradingPatternScanner | Synthetic-data claim only | Pending | Real-market validation required | Not integrated |
| Precise Patterns | Work-in-progress; GPL-3.0 noted | Pending | Pending | Not integrated |
| Chart Pattern Backtester | Repository/availability unverified | Pending | Pending | Not integrated |
| HarmonicPatterns | MIT observed in prior initial review | Pending | Pending | Not integrated |
| Open Harmonics Pine | MPL-2.0 noted | Pending | Pending | Not integrated |
| Smart Money Concepts | Licence requires recheck | Pending | Pending | Not integrated |
| SMC Zones | PolyForm Noncommercial noted | Pending | Not applicable as production dependency without permission | Reference only |
| QuantLab | Initial triage only | Audit framework internals pending | Pending | Not integrated |
| Daru Quant Research Framework | Apache-2.0 observed in prior initial review | Audit framework internals pending | Pending | Not integrated |
| Event-Driven Backtester | MIT observed in prior initial review | Audit execution assumptions pending | Negative OOS claim needs reproduction | Not integrated |

## Native detector

| Detector | Implementation tests | Genuine-market replay | Profitability validation |
|---|---|---|---|
| Two-candle body engulfing | Passing | Harness implemented; dataset replay pending | Not performed |

Status labels are deliberately conservative. Prior initial research is not a substitute for a current, source-level audit.
