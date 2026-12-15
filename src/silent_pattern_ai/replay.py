"""Deterministic historical detector replay; does not simulate trading P&L."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .data_quality import validate_candle_series
from .detectors import PatternDetector, build_context
from .models import Candle, PatternEvidence


@dataclass(frozen=True, slots=True)
class ReplayObservation:
    """Detector output captured at one historical candle-close decision time."""

    candle_index: int
    as_of: datetime
    evidence: PatternEvidence


def replay_detector(
    candles: tuple[Candle, ...],
    detector: PatternDetector,
) -> tuple[ReplayObservation, ...]:
    """Replay a detector chronologically, exposing only data closed by each bar.

    Input must be a structurally valid, single-symbol, single-timeframe series.
    Each evaluation receives the prefix available at that candle's close.
    """
    errors = validate_candle_series(candles)
    if errors:
        raise ValueError("invalid replay candle series: " + "; ".join(errors))

    observations: list[ReplayObservation] = []
    symbol = candles[0].symbol
    timeframe = candles[0].timeframe

    for index, candle in enumerate(candles):
        as_of = candle.closed_at
        context = build_context(
            candles[: index + 1],
            symbol=symbol,
            timeframe=timeframe,
            as_of=as_of,
        )
        for evidence in detector.detect(context):
            if evidence.observed_at > as_of:
                raise ValueError("detector emitted evidence from after the replay decision time")
            observations.append(
                ReplayObservation(
                    candle_index=index,
                    as_of=as_of,
                    evidence=evidence,
                )
            )

    return tuple(observations)
