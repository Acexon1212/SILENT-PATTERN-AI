# TA-Lib source audit — CDLENGULFING

**Disposition: selected for a narrow, optional adapter; not approved as a blanket dependency for every TA-Lib function.**

## Source inspected

- Core repository: https://github.com/TA-Lib/ta-lib
- Python wrapper: https://github.com/TA-Lib/ta-lib-python
- Core licence: root `LICENSE`, BSD-style 3-clause terms.
- Python wrapper licence: root `LICENSE`, BSD 2-Clause.
- Detector implementation: `src/ta_func/ta_CDLENGULFING.c`.
- Python interface: `talib.CDLENGULFING(open, high, low, close)`.

The two current licence files were inspected directly. Preserve their applicable notices and disclaimers if source or binaries are redistributed. This adapter calls the upstream package and does not copy upstream implementation code.

## Detector behaviour observed in source

- `TA_CDLENGULFING_Lookback()` returns 2, so the first output needs three candles indexed 0, 1 and 2.
- The implementation evaluates the current candle against the immediately preceding candle's real body.
- It emits signed integer pattern codes: positive for bullish and negative for bearish. The source distinguishes full and partial body-engulfing matches (commonly +100/-100 and +80/-80).
- The function uses open and close for the engulfing comparison; high and low are accepted as API inputs but are not used in the comparison shown in this implementation.
- The output is aligned to the candle index being evaluated (display shift 0).
- The adapter only calls the function with the platform's already-closed evaluation context. It does not fetch data or inspect future candles.

## Scope and caveats

- This is a code-level causal review of this function, not proof that every TA-Lib pattern function is non-repainting.
- A pattern code is not a calibrated probability, accuracy score, or evidence of profitability.
- No strategy trades, P&L, win rate, or strategy backtest are run by this adapter.
- The adapter is optional and imports TA-Lib only when used. The main package remains free of a mandatory native dependency.
- The adapter has unit tests using a controlled fake function. Those tests verify the adapter contract, not upstream TA-Lib numerical parity or real-market detection quality.
- Genuine-market replay and direct parity testing against an installed TA-Lib build remain pending.
- Native engulfing and TA-Lib engulfing intentionally remain separate detectors: their definitions can differ at boundary cases.

## Decision

Proceed with only `CDLENGULFING` as the first third-party detector adapter. Keep all other registered candidates in the register. Do not integrate TA-Lib's backtesting or ranking features.
