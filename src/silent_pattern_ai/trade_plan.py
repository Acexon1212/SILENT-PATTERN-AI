"""Evidence-gated trade-plan assembly; never invents market prices.

All price candidates must be supplied by upstream confirmed structure/pivot
analysis with provenance and observation timestamps. This module only validates
directional readiness and trade geometry.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from .multi_timeframe import MultiTimeframeAnalysis
from .pivot_points import TradePlan, build_trade_plan


@dataclass(frozen=True, slots=True)
class PriceEvidence:
    price: float
    source: str
    observed_at: datetime
    symbol: str
    timeframe: str
    confirmed: bool = True


@dataclass(frozen=True, slots=True)
class TradePlanDecision:
    status: str
    direction: str | None
    plan: TradePlan | None
    reasons: tuple[str, ...]
    evidence_sources: tuple[str, ...]


def generate_trade_plan(
    analysis: MultiTimeframeAnalysis,
    *,
    entry: PriceEvidence | None,
    stop_loss: PriceEvidence | None,
    target_levels: Sequence[PriceEvidence],
    as_of: datetime,
    minimum_reward_risk: float = 1.0,
) -> TradePlanDecision:
    """Create a plan only from aligned MTF evidence and confirmed supplied levels.

    The function does not discover or estimate any price. Entry, stop and target
    levels must be supplied by a causal upstream detector and carry provenance.
    """
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    if not math.isfinite(minimum_reward_risk) or minimum_reward_risk <= 0:
        raise ValueError("minimum_reward_risk must be finite and positive")

    reasons: list[str] = []
    if analysis.as_of.tzinfo is None or analysis.as_of.utcoffset() is None:
        reasons.append("Multi-timeframe analysis timestamp must be timezone-aware.")
    elif analysis.as_of > as_of:
        reasons.append("Multi-timeframe analysis is newer than the requested cutoff.")
    if analysis.status != "ALIGNED":
        reasons.append("Multi-timeframe evidence is not fully aligned.")
    if not analysis.directional_meter.complete:
        reasons.append("Directional meter coverage is incomplete.")
    if analysis.overall_bias not in {"BULLISH", "BEARISH"}:
        reasons.append("No unanimous bullish or bearish direction is available.")

    direction = (
        "LONG" if analysis.overall_bias == "BULLISH" else
        "SHORT" if analysis.overall_bias == "BEARISH" else None
    )
    supplied = [("entry", entry), ("stop_loss", stop_loss)]
    supplied.extend((f"target[{index}]", item) for index, item in enumerate(target_levels))
    for label, item in supplied:
        if item is None:
            reasons.append(f"Missing {label} price evidence.")
            continue
        if not math.isfinite(item.price) or item.price <= 0:
            reasons.append(f"{label} price must be finite and positive.")
        if not isinstance(item.source, str) or not item.source.strip():
            reasons.append(f"{label} evidence requires a source identifier.")
        if item.symbol != analysis.symbol:
            reasons.append(f"{label} evidence symbol does not match the analyzed market.")
        if not isinstance(item.timeframe, str) or not item.timeframe.strip():
            reasons.append(f"{label} evidence requires a timeframe identifier.")
        if item.observed_at.tzinfo is None or item.observed_at.utcoffset() is None:
            reasons.append(f"{label} timestamp must be timezone-aware.")
        elif item.observed_at > as_of:
            reasons.append(f"{label} evidence is from after the requested cutoff.")
        if not item.confirmed:
            reasons.append(f"{label} evidence is not confirmed.")

    if reasons:
        return TradePlanDecision("WAIT", direction, None, tuple(dict.fromkeys(reasons)), ())

    assert entry is not None and stop_loss is not None
    sources = tuple(dict.fromkeys(
        item.source for item in (entry, stop_loss, *target_levels)
    ))
    try:
        plan = build_trade_plan(
            direction=direction,
            entry=entry.price,
            stop_loss=stop_loss.price,
            target_levels=tuple(item.price for item in target_levels),
            minimum_reward_risk=minimum_reward_risk,
        )
    except ValueError as exc:
        return TradePlanDecision("WAIT", direction, None, (str(exc),), sources)

    if plan is None:
        return TradePlanDecision(
            "WAIT", direction, None,
            ("Supplied levels do not provide valid stop geometry and two targets meeting the minimum reward/risk.",),
            sources,
        )
    return TradePlanDecision("QUALIFIED", direction, plan, (), sources)
