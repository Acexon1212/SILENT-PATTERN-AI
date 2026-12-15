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


def _retracement(start: float, end: float, reference_start: float,
                 reference_end: float) -> float:
    denominator = abs(reference_end - reference_start)
    if denominator == 0:
        return float("inf")
    return abs(end - start) / denominator


def detect_gartley_patterns(
    swings: Sequence[SwingPoint],
    *,
    as_of: datetime,
    tolerance: float = 0.08,
) -> tuple[HarmonicPattern, ...]:
    """Find completed Gartley-like XABCD sequences among confirmed swings.

    Ratio targets: AB/XA=.618, BC/AB=.382-.886, CD/BC=1.272-1.618,
    AD/XA=.786. All five pivots must be alternating and confirmed by as_of.
    This strict ratio template is a research detector, not a forecast.
    """
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    if not 0 < tolerance < 0.5:
        raise ValueError("tolerance must be between zero and 0.5")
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
        ab_xa = _retracement(a.price, b.price, x.price, a.price)
        bc_ab = _retracement(b.price, c.price, a.price, b.price)
        cd_bc = _retracement(c.price, d.price, b.price, c.price)
        ad_xa = _retracement(a.price, d.price, x.price, a.price)
        if not (
            abs(ab_xa - 0.618) <= tolerance
            and 0.382 - tolerance <= bc_ab <= 0.886 + tolerance
            and 1.272 - tolerance <= cd_bc <= 1.618 + tolerance
            and abs(ad_xa - 0.786) <= tolerance
        ):
            continue
        direction = "BULLISH" if x.kind == "LOW" else "BEARISH"
        results.append(HarmonicPattern(
            "GARTLEY", direction, x.price, a.price, b.price, c.price, d.price,
            x.pivot_opened_at, a.pivot_opened_at, b.pivot_opened_at,
            c.pivot_opened_at, d.pivot_opened_at,
            max(point.confirmed_at for point in (x, a, b, c, d)),
            (ab_xa, bc_ab, cd_bc, ad_xa),
        ))
    return tuple(results)
