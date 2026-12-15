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
    ratio_names: tuple[str, ...]
    ratios: tuple[float, ...]


# Each family specifies only the ratios that define it. The caller tolerance
# widens each boundary. Shark uses AD/XA; Cypher uses CD/XC.
SPECS: dict[str, tuple[tuple[str, tuple[float, float]], ...]] = {
    "GARTLEY": (
        ("AB_XA", (0.618, 0.618)), ("BC_AB", (0.382, 0.886)),
        ("CD_BC", (1.272, 1.618)), ("AD_XA", (0.786, 0.786)),
    ),
    "BAT": (
        ("AB_XA", (0.382, 0.500)), ("BC_AB", (0.382, 0.886)),
        ("CD_BC", (1.618, 2.618)), ("AD_XA", (0.886, 0.886)),
    ),
    "BUTTERFLY": (
        ("AB_XA", (0.786, 0.786)), ("BC_AB", (0.382, 0.886)),
        ("CD_BC", (1.618, 2.240)), ("AD_XA", (1.270, 1.270)),
    ),
    "CRAB": (
        ("AB_XA", (0.382, 0.618)), ("BC_AB", (0.382, 0.886)),
        ("CD_BC", (2.240, 3.618)), ("AD_XA", (1.618, 1.618)),
    ),
    "SHARK": (
        ("AB_XA", (0.500, 0.886)), ("BC_AB", (1.130, 1.618)),
        ("CD_BC", (1.618, 2.240)), ("AD_XA", (0.886, 1.130)),
    ),
    "CYPHER": (
        ("AB_XA", (0.382, 0.786)), ("BC_AB", (1.272, 1.414)),
        ("CD_XC", (0.786, 0.786)),
    ),
}


def _ratio(start: float, end: float, reference_start: float,
           reference_end: float) -> float:
    denominator = abs(reference_end - reference_start)
    return abs(end - start) / denominator if denominator else float("inf")


def detect_harmonic_patterns(
    swings: Sequence[SwingPoint],
    *,
    as_of: datetime,
    patterns: tuple[str, ...] = (
        "GARTLEY", "BAT", "BUTTERFLY", "CRAB", "SHARK", "CYPHER"
    ),
    tolerance: float = 0.08,
) -> tuple[HarmonicPattern, ...]:
    """Detect completed XABCD templates using confirmed alternating pivots.

    No projected D point or developing pattern is emitted. Shark and Cypher
    use their own ratio sets rather than forcing all families into one formula.
    These are geometric labels, not forecasts or claims of profitability.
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
        measured = {
            "AB_XA": _ratio(a.price, b.price, x.price, a.price),
            "BC_AB": _ratio(b.price, c.price, a.price, b.price),
            "CD_BC": _ratio(c.price, d.price, b.price, c.price),
            "AD_XA": _ratio(a.price, d.price, x.price, a.price),
            "CD_XC": _ratio(c.price, d.price, x.price, c.price),
        }
        for name in selected:
            spec = SPECS[name]
            ratio_names = tuple(key for key, _ in spec)
            ratios = tuple(measured[key] for key in ratio_names)
            if all(
                low - tolerance <= value <= high + tolerance
                for value, (_, (low, high)) in zip(ratios, spec, strict=True)
            ):
                direction = "BULLISH" if x.kind == "LOW" else "BEARISH"
                results.append(HarmonicPattern(
                    name, direction, x.price, a.price, b.price, c.price, d.price,
                    x.pivot_opened_at, a.pivot_opened_at, b.pivot_opened_at,
                    c.pivot_opened_at, d.pivot_opened_at,
                    max(point.confirmed_at for point in (x, a, b, c, d)),
                    ratio_names, ratios,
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
