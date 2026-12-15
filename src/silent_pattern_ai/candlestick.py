"""Deterministic two-candle engulfing pattern detector."""

from __future__ import annotations

from collections.abc import Sequence

from .detectors import EvaluationContext
from .models import PatternEvidence, SignalStatus


class CandlestickPatternDetector:
    """Detect strict bullish and bearish body-engulfing patterns.

    Minimum history: two fully closed candles. Confirmation occurs only after
    the second candle closes. The detector uses candle bodies, not full wicks.
    """

    detector_id = "native.candlestick.engulfing"
    version = "1.0.0"

    def detect(self, context: EvaluationContext) -> Sequence[PatternEvidence]:
        if len(context.candles) < 2:
            return ()

        previous, current = context.candles[-2:]
        previous_body = abs(previous.close - previous.open)
        current_body = abs(current.close - current.open)
        if previous_body == 0 or current_body == 0:
            return ()

        bullish = (
            previous.close < previous.open
            and current.close > current.open
            and current.open <= previous.close
            and current.close >= previous.open
        )
        bearish = (
            previous.close > previous.open
            and current.close < current.open
            and current.open >= previous.close
            and current.close <= previous.open
        )
        if not bullish and not bearish:
            return ()

        direction = "Bullish" if bullish else "Bearish"
        return (
            PatternEvidence(
                pattern_name=f"{direction} Engulfing",
                detector_id=self.detector_id,
                detector_version=self.version,
                symbol=context.symbol,
                timeframe=context.timeframe,
                status=SignalStatus.CONFIRMED,
                observed_at=current.closed_at,
                evidence=(
                    "The previous candle has a non-zero body.",
                    "The latest closed candle has the opposite direction.",
                    "The latest candle body fully covers the previous candle body.",
                    "Confirmation is based only on the two latest closed candles.",
                ),
                limitations=(
                    "Pattern recognition only; no profitability or win-rate claim.",
                    "No trend, volume, volatility, or market-regime filter is applied.",
                    "Wicks are excluded from the engulfing comparison.",
                ),
            ),
        )
