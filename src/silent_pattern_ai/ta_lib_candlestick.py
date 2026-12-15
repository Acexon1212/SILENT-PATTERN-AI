"""Optional adapter for TA-Lib's CDLENGULFING recognizer.

TA-Lib is loaded lazily so the core package remains dependency-free. The
adapter only evaluates the closed-candle snapshot supplied by the platform.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from .detectors import EvaluationContext
from .models import PatternEvidence, SignalStatus

PatternFunction = Callable[
    [Sequence[float], Sequence[float], Sequence[float], Sequence[float]],
    Sequence[int | float],
]


class TaLibEngulfingDetector:
    """Wrap TA-Lib CDLENGULFING without exposing its array API to the platform.

    Minimum history: three fully closed candles (TA-Lib lookback is two).
    Confirmation occurs at the close of the latest candle. TA-Lib's signed
    output is preserved as evidence metadata; it is not a probability.
    """

    detector_id = "third_party.ta_lib.cdl_engulfing"
    version = "0.1.0"

    def __init__(self, pattern_function: PatternFunction | None = None) -> None:
        self._pattern_function = pattern_function

    def _get_pattern_function(self) -> PatternFunction:
        if self._pattern_function is not None:
            return self._pattern_function

        try:
            import numpy as np
            import talib
        except ImportError as exc:
            raise RuntimeError(
                "TA-Lib adapter requires the optional 'talib' extra: "
                "install silent-pattern-ai[talib]"
            ) from exc

        def run(
            opens: Sequence[float],
            highs: Sequence[float],
            lows: Sequence[float],
            closes: Sequence[float],
        ) -> Sequence[int | float]:
            return talib.CDLENGULFING(
                np.asarray(opens, dtype=np.float64),
                np.asarray(highs, dtype=np.float64),
                np.asarray(lows, dtype=np.float64),
                np.asarray(closes, dtype=np.float64),
            )

        return run

    def detect(self, context: EvaluationContext) -> Sequence[PatternEvidence]:
        if len(context.candles) < 3:
            return ()

        candles = context.candles
        output = self._get_pattern_function()(
            [c.open for c in candles],
            [c.high for c in candles],
            [c.low for c in candles],
            [c.close for c in candles],
        )
        if len(output) != len(candles):
            raise ValueError("TA-Lib CDLENGULFING output length must match input candles")

        raw_value = int(output[-1])
        if raw_value == 0:
            return ()

        direction = "Bullish" if raw_value > 0 else "Bearish"
        return (
            PatternEvidence(
                pattern_name=f"{direction} Engulfing (TA-Lib)",
                detector_id=self.detector_id,
                detector_version=self.version,
                symbol=context.symbol,
                timeframe=context.timeframe,
                status=SignalStatus.CONFIRMED,
                observed_at=candles[-1].closed_at,
                evidence=(
                    f"TA-Lib CDLENGULFING returned {raw_value} on the latest closed candle.",
                    "The result was calculated only from candles present in the evaluation context.",
                    "The TA-Lib output magnitude is a pattern code, not a probability or accuracy score.",
                ),
                limitations=(
                    "Pattern recognition only; no profitability or win-rate claim.",
                    "No trend, volume, volatility, or market-regime filter is applied.",
                    "TA-Lib requires at least three candles for this function's documented lookback.",
                ),
            ),
        )
