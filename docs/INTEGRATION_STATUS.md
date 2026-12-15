# Integration status

The native two-candle body-engulfing detector remains available as an independent baseline. A first optional third-party adapter now wraps TA-Lib's `CDLENGULFING` function. The upstream implementation is called through its Python package; upstream source code has not been copied into this repository.

| Candidate | Source/licence audit | Causal/repaint audit | Independent performance validation | Integration |
|---|---|---|---|---|
| TA-Lib | Core and Python wrapper BSD licences inspected; CDLENGULFING source inspected | Function uses current and preceding candle bodies; adapter accepts only closed context; real parity/replay pending | Not performed | Optional CDLENGULFING adapter added; runtime verification pending |
| OHLC Candlestick Patterns | Initial triage only | Pending | Pending | Not integrated |
| TrendLib | Licence discrepancy to resolve | Pending | Pending | Not integrated |
| yfinance-ta-patterns | README and MIT licence observed; includes strategy backtesting/ranking features | Pending | Pending | Not integrated; backtesting features excluded from current scope |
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

## Detector status

| Detector | Adapter tests | Upstream runtime/parity | Genuine-market replay | Profitability validation |
|---|---|---|---|---|
| Native two-candle body engulfing | Passing in prior CI | Not applicable | Dataset replay pending | Not performed |
| TA-Lib CDLENGULFING | Added; CI pending | Pending optional dependency install and parity tests | Pending | Not performed |

The TA-Lib adapter is optional: install with `pip install -e ".[talib,dev]"`. The core package does not gain a mandatory native dependency.

Status labels remain conservative. Unit tests with controlled/fake outputs do not establish real-market detection quality or profitability.
