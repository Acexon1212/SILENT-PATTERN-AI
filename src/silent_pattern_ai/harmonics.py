"""Causal harmonic-pattern ratios using confirmed swing pivots."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from .market_structure import SwingPoint


@dataclass(frozen=True, slots=True)
class HarmonicPattern:
    name: str
    direction: str
    x_price: float
    a_price: float
    b_price: float
    c_price: float
    d_price: float
    x_at: datetime
    a_at: datetime
    b_at: datetime
    c_at: datetime
    d_at: datetime
    confirmed_at: datetime
    ratios: tuple[float, float, float, float]


# Each tuple is (AB/XA target or range, BC/AB range, CD/BC range,
# AD/XA target). All ranges are widened by the caller's tolerance.
SPECS = {
    "GARTLEY": ((0.618, 0.618), (0.382, 0.886), (1.272, 1.618), (0.786, 0.786)),
    "BAT": ((0.382, 0.500), (0.382, 0.886), (1.618, 2.618), (0.886, 0.886)),
    "BUTTERFLY": ((0.786, 0.786), (0.382, 0.886), (1.618, 2.240), (1.270, 1.270)),
    "CRAB": ((0.382, 0.618), (0.382, 0.886), (2.240, 3.618), (1.618, 1.618)),
}


def _ratio(start: float, end: float, reference_start: float,
           reference_end: float) -> float:
    denominator = abs(reference_end - reference_start)
    return abs(end - start) / denominator if denominator else float("inf")


def detect_harmonic_patterns(
    swings: Sequence[SwingPoint],
    *,
    as_of: datetime,
    patterns: tuple[str, ...] = ("GARTLEY", "BAT", "BUTTERFLY", "CRAB"),
    tolerance: float = 0.08,
) -> tuple[HarmonicPattern, ...]:
    """Detect completed XABCD ratio templates among confirmed alternating pivots.

    This first implementation covers Gartley, Bat, Butterfly and Crab.
    Ratios are evaluated on confirmed pivots only; no projected D point or
    developing pattern is emitted. Pattern geometry is descriptive, not a
    forecast or a claim of profitability.
    """
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    if not 0 < tolerance < 0.5:
        raise ValueError("tolerance must be between zero and 0.5")
    selected = tuple(name.upper() for name in patterns)
    if not selected or any(name not in SPECS for name in selected):
        raise ValueError("patterns must contain supported harmonic families")
    ordered = sorted(swings, key=lambda point: point.pivot_opened_at)
    if any(point.confirmed_at > as_of for point in ordered):
        raise ValueError("unconfirmed/future swing supplied")

    results: list[HarmonicPattern] = []
    for index in range(len(ordered) - 4):
        x, a, b, c, d = ordered[index:index + 5]
        if [p.kind for p in (x, a, b, c, d)] not in (
            ["LOW", "HIGH", "LOW", "HIGH", "LOW"],
            ["HIGH", "LOW", "HIGH", "LOW", "HIGH"],
        ):
            continue
        xa = abs(a.price - x.price)
        if xa == 0:
            continue
        measured = (
            _ratio(a.price, b.price, x.price, a.price),
            _ratio(b.price, c.price, a.price, b.price),
            _ratio(c.price, d.price, b.price, c.price),
            _ratio(a.price, d.price, x.price, a.price),
        )
        for name in selected:
            spec = SPECS[name]
            if all(
                low - tolerance <= value <= high + tolerance
                for value, (low, high) in zip(measured, spec, strict=True)
            ):
                direction = "BULLISH" if x.kind == "LOW" else "BEARISH"
                results.append(HarmonicPattern(
                    name, direction, x.price, a.price, b.price, c.price, d.price,
                    x.pivot_opened_at, a.pivot_opened_at, b.pivot_opened_at,
                    c.pivot_opened_at, d.pivot_opened_at,
                    max(point.confirmed_at for point in (x, a, b, c, d)),
                    measured,
                ))
    return tuple(results)


def detect_gartley_patterns(
    swings: Sequence[SwingPoint],
    *,
    as_of: datetime,
    tolerance: float = 0.08,
) -> tuple[HarmonicPattern, ...]:
    """Compatibility wrapper for the original Gartley-only detector."""
    return detect_harmonic_patterns(
        swings, as_of=as_of, patterns=("GARTLEY",), tolerance=tolerance
    )
