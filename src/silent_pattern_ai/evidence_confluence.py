"""Independent evidence aggregation without invented confidence or double-counting.

Each independence_group contributes at most one directional vote. Related
indicators/detectors must share a group; contradictory evidence inside one
group is marked internally conflicted and contributes no directional vote.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ConfluenceEvidence:
    evidence_id: str
    detector_id: str
    family: str
    independence_group: str
    symbol: str
    timeframe: str
    direction: str
    status: str
    observed_at: datetime
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ConfluenceReport:
    symbol: str
    as_of: datetime
    status: str
    direction: str
    bullish_groups: tuple[str, ...]
    bearish_groups: tuple[str, ...]
    internally_conflicted_groups: tuple[str, ...]
    neutral_groups: tuple[str, ...]
    accepted_evidence_ids: tuple[str, ...]
    ignored_evidence_ids: tuple[str, ...]
    reasons: tuple[str, ...]


def aggregate_confluence(
    evidence: tuple[ConfluenceEvidence, ...] | list[ConfluenceEvidence],
    *,
    symbol: str,
    as_of: datetime,
) -> ConfluenceReport:
    """Aggregate confirmed, point-in-time evidence by independent group.

    This deliberately returns no numeric score, probability, confidence, or
    strength ranking. Correlated detectors must use the same independence
    group (for example, multiple moving-average signals from one trend family).
    """
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError("symbol must be non-empty")
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")

    normalized_symbol = symbol.strip().upper()
    seen: dict[str, ConfluenceEvidence] = {}
    accepted: list[ConfluenceEvidence] = []
    ignored: list[str] = []

    for item in evidence:
        if not isinstance(item, ConfluenceEvidence):
            raise TypeError("evidence items must be ConfluenceEvidence")
        required = (
            item.evidence_id, item.detector_id, item.family,
            item.independence_group, item.symbol, item.timeframe,
        )
        if any(not isinstance(value, str) or not value.strip() for value in required):
            raise ValueError("evidence identifiers, family, group, symbol and timeframe are required")
        if item.direction not in {"BULLISH", "BEARISH", "NEUTRAL"}:
            raise ValueError("direction must be BULLISH, BEARISH or NEUTRAL")
        if item.status not in {"CONFIRMED", "DEVELOPING", "INVALIDATED", "UNVERIFIED"}:
            raise ValueError("unsupported evidence status")
        if item.observed_at.tzinfo is None or item.observed_at.utcoffset() is None:
            raise ValueError("evidence timestamps must be timezone-aware")
        if item.symbol.strip().upper() != normalized_symbol:
            raise ValueError("all evidence must match the requested symbol")

        previous = seen.get(item.evidence_id)
        if previous is not None:
            if previous != item:
                raise ValueError("conflicting records share an evidence_id")
            continue
        seen[item.evidence_id] = item

        if item.status != "CONFIRMED" or item.observed_at > as_of:
            ignored.append(item.evidence_id)
            continue
        accepted.append(item)

    directions_by_group: dict[str, set[str]] = defaultdict(set)
    for item in accepted:
        directions_by_group[item.independence_group].add(item.direction)

    bullish = tuple(sorted(
        group for group, directions in directions_by_group.items()
        if directions == {"BULLISH"}
    ))
    bearish = tuple(sorted(
        group for group, directions in directions_by_group.items()
        if directions == {"BEARISH"}
    ))
    neutral = tuple(sorted(
        group for group, directions in directions_by_group.items()
        if directions == {"NEUTRAL"}
    ))
    conflicted = tuple(sorted(
        group for group, directions in directions_by_group.items()
        if "BULLISH" in directions and "BEARISH" in directions
    ))

    if bullish and bearish:
        status, direction = "CONFLICT", "MIXED"
        reasons = ("Independent evidence groups disagree; directional output is withheld.",)
    elif bullish:
        status, direction = "ALIGNED", "BULLISH"
        reasons = ("Confirmed independent groups support a bullish direction.",)
    elif bearish:
        status, direction = "ALIGNED", "BEARISH"
        reasons = ("Confirmed independent groups support a bearish direction.",)
    else:
        status, direction = "WAIT", "UNAVAILABLE"
        reasons = ("No confirmed directional evidence is available.",)

    if conflicted:
        reasons += ("At least one independence group contains both bullish and bearish evidence; it was excluded.",)
    if neutral:
        reasons += ("Neutral groups are reported separately and do not vote directionally.",)

    return ConfluenceReport(
        normalized_symbol,
        as_of,
        status,
        direction,
        bullish,
        bearish,
        conflicted,
        neutral,
        tuple(item.evidence_id for item in accepted),
        tuple(ignored),
        reasons,
    )
