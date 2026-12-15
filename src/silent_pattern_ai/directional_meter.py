"""Weighted five-state directional meter for multi-timeframe evidence."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

WEIGHTS = {"1d": 5.0, "4h": 4.0, "1h": 3.0, "15m": 2.0, "5m": 1.0}


@dataclass(frozen=True, slots=True)
class DirectionalMeter:
    score: float
    label: str
    coverage_percent: float
    ready_timeframes: int
    required_timeframes: int
    complete: bool


def build_directional_meter(
    evidence: Sequence[tuple[str, str, str]],
) -> DirectionalMeter:
    """Build a -100..+100 evidence gauge from (timeframe, status, bias) tuples."""
    if not evidence:
        raise ValueError("at least one timeframe evidence item is required")
    names = [timeframe.strip().lower() for timeframe, _, _ in evidence]
    if any(not name for name in names) or len(set(names)) != len(names):
        raise ValueError("timeframe names must be unique and non-empty")
    total = ready_weight = 0.0
    ready = 0
    for timeframe, status, bias in evidence:
        if status != "READY":
            continue
        direction = {"BULLISH": 1.0, "BEARISH": -1.0, "NEUTRAL": 0.0}.get(bias)
        if direction is None:
            raise ValueError("ready timeframe must have a recognized directional bias")
        weight = WEIGHTS.get(timeframe.strip().lower(), 1.0)
        total += direction * weight
        ready_weight += weight
        ready += 1
    score = total / ready_weight * 100 if ready_weight else 0.0
    label = (
        "STRONG_BUY" if score >= 70 else
        "BUY" if score >= 30 else
        "STRONG_SELL" if score <= -70 else
        "SELL" if score <= -30 else "NEUTRAL"
    )
    required = len(evidence)
    return DirectionalMeter(
        round(score, 2), label, round(ready / required * 100, 2),
        ready, required, ready == required,
    )
