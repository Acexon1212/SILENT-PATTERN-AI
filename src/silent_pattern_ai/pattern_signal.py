"""Evidence-gated pattern signals.

Forward-return event studies are research diagnostics, not strategy backtests.
A detector can affect the trading signal only after an explicit, reproducible
strategy backtest record is supplied and passes the minimum acceptance gates.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class EventStudy:
    events: int
    horizon_bars: int
    cost_bps_per_side: float
    win_rate: float
    mean_net_return: float
    profit_factor: float
    expectancy_positive: bool


def evaluate_forward_events(
    closes: Sequence[float],
    event_indices: Sequence[int],
    *,
    direction: str,
    horizon_bars: int = 5,
    cost_bps_per_side: float = 5.0,
) -> EventStudy:
    """Measure non-overlapping-independent event outcomes using close-to-close returns.

    This is an artificial/research event study only: it does not model stop/target
    fills, spread paths, order execution, or portfolio sizing and must never by
    itself authorize a live signal.
    """
    if direction not in {"BULLISH", "BEARISH"}:
        raise ValueError("direction must be BULLISH or BEARISH")
    if horizon_bars < 1 or not isfinite(cost_bps_per_side) or cost_bps_per_side < 0:
        raise ValueError("invalid horizon or transaction cost")
    if any(not isfinite(value) or value <= 0 for value in closes):
        raise ValueError("closes must be finite and positive")
    returns: list[float] = []
    last_used = -1
    cost = 2.0 * cost_bps_per_side / 10_000.0
    for index in sorted(set(event_indices)):
        if index < 0 or index + horizon_bars >= len(closes):
            continue
        if index <= last_used:
            continue
        raw = closes[index + horizon_bars] / closes[index] - 1.0
        signed = raw if direction == "BULLISH" else -raw
        returns.append(signed - cost)
        last_used = index + horizon_bars
    if not returns:
        return EventStudy(0, horizon_bars, cost_bps_per_side, 0.0, 0.0, 0.0, False)
    wins = [value for value in returns if value > 0]
    gains = sum(wins)
    losses = -sum(value for value in returns if value < 0)
    factor = gains / losses if losses > 0 else (float("inf") if gains > 0 else 0.0)
    mean = sum(returns) / len(returns)
    return EventStudy(len(returns), horizon_bars, cost_bps_per_side,
                      len(wins) / len(returns), mean, factor, mean > 0)


def backtest_record_qualifies(record: Mapping[str, object] | None) -> bool:
    """Require a real strategy backtest record, not a detector unit test/event study."""
    if not record or record.get("kind") != "STRATEGY_BACKTEST":
        return False
    try:
        trades = int(record["closed_trades"])
        expectancy = float(record["net_expectancy"])
        profit_factor = float(record["profit_factor"])
        out_of_sample = bool(record["out_of_sample"])
        costs_included = bool(record["costs_included"])
        dataset_id = str(record["dataset_id"]).strip()
        report_id = str(record["report_id"]).strip()
    except (KeyError, TypeError, ValueError):
        return False
    return (
        trades >= 30 and isfinite(expectancy) and expectancy > 0
        and (isfinite(profit_factor) or profit_factor == float("inf"))
        and profit_factor >= 1.2 and out_of_sample and costs_included
        and bool(dataset_id) and bool(report_id)
    )


def build_pattern_signal(
    patterns: Sequence[Mapping[str, object]],
    validation_registry: Mapping[str, Mapping[str, object]],
    *,
    stale: bool,
    candle_count: int,
) -> dict[str, object]:
    """Aggregate only validated pattern families; unvalidated evidence is ignored."""
    eligible: list[Mapping[str, object]] = []
    ignored = 0
    for pattern in patterns:
        family = str(pattern.get("type", ""))
        record = validation_registry.get(family)
        if (
            pattern.get("direction") in {"BULLISH", "BEARISH"}
            and pattern.get("status") in {"CONFIRMED", "ACTIVE"}
            and backtest_record_qualifies(record)
        ):
            eligible.append(pattern)
        else:
            ignored += 1
    bulls = sum(item.get("direction") == "BULLISH" for item in eligible)
    bears = sum(item.get("direction") == "BEARISH" for item in eligible)
    if stale or candle_count < 100 or (bulls and bears) or not eligible:
        position = "WAIT"
        reason = "No fresh, non-conflicting pattern family has passed the strategy-backtest gate."
    elif bulls:
        position = "BUY"
        reason = "Validated bullish pattern evidence only; confirm CORE multi-timeframe alignment."
    else:
        position = "SELL"
        reason = "Validated bearish pattern evidence only; confirm CORE multi-timeframe alignment."
    return {
        "position": position,
        "bullish_count": bulls,
        "bearish_count": bears,
        "qualified_patterns": sorted({str(item.get("type")) for item in eligible}),
        "ignored_unvalidated_count": ignored,
        "reason": reason,
        "trade_plan": None,
        "pivot_zone_effect": "WAIT_FOR_CONFIRMED_PIVOT_OR_STRUCTURE_CONFLUENCE",
    }


FAMILY_WEIGHTS = {
    "CANDLESTICK": 0.8,
    "HARMONIC": 0.9,
    "FAIR_VALUE_GAP": 0.75,
    "ORDER_BLOCK": 0.9,
    "STRUCTURE_BREAK": 1.0,
}


def build_evidence_meter(
    patterns: Sequence[Mapping[str, object]],
    pivot_zones: Sequence[Mapping[str, object]],
    *,
    stale: bool,
    candle_count: int,
    validation_registry: Mapping[str, Mapping[str, object]] | None = None,
) -> dict[str, object]:
    """Build a live, provisional directional meter from independent evidence.

    This is an evidence gauge, not a strategy backtest or trade authorization.
    Unvalidated detections can move the needle weakly; creator-validated
    families receive a stronger weight only when a verifiable record exists.
    """
    if stale or candle_count < 20:
        return {
            "score": 0.0, "position": "WAIT / UNASSESSED",
            "bullish_count": 0, "bearish_count": 0,
            "pattern_count": 0, "pivot_count": 0,
            "validated_count": 0, "evidence_state": "WAIT",
            "reason": "Feed is stale or there are too few closed candles.",
        }

    registry = validation_registry or {}
    # Cap each family to one directional contribution to avoid counting many
    # correlated instances of the same detector as independent confluence.
    family_scores: dict[str, float] = {}
    validated_families: set[str] = set()
    for pattern in patterns:
        family = str(pattern.get("type", "")).upper()
        direction = pattern.get("direction")
        status = str(pattern.get("status", "")).upper()
        if direction not in {"BULLISH", "BEARISH"} or status not in {
            "CONFIRMED", "ACTIVE", "DEVELOPING", "PARTIALLY_MITIGATED"
        }:
            continue
        weight = FAMILY_WEIGHTS.get(family, 0.45)
        if backtest_record_qualifies(registry.get(family)):
            weight *= 1.5
            validated_families.add(family)
        signed = weight if direction == "BULLISH" else -weight
        # For repeated instances of a family, retain the strongest current
        # directional evidence rather than summing correlated detections.
        current = family_scores.get(family, 0.0)
        if abs(signed) > abs(current):
            family_scores[family] = signed

    pattern_net = sum(family_scores.values())
    pattern_bull = sum(value > 0 for value in family_scores.values())
    pattern_bear = sum(value < 0 for value in family_scores.values())

    # Pivot zones are derived from confirmed swing clusters. Nearby support
    # leans bullish; nearby resistance leans bearish. Only the nearest zone on
    # each side can contribute, preventing a dense chart from inflating score.
    nearest: dict[str, tuple[float, float]] = {}
    for zone in pivot_zones:
        bias = str(zone.get("bias", "")).upper()
        distance = float(zone.get("distance_fraction", 1.0))
        weight = float(zone.get("weight", 0.0))
        if bias not in {"BULLISH", "BEARISH"} or not isfinite(distance) or not isfinite(weight):
            continue
        if distance < 0 or distance > 0.0125 or weight <= 0:
            continue
        previous = nearest.get(bias)
        if previous is None or distance < previous[0]:
            nearest[bias] = (distance, weight)
    pivot_net = sum(weight if bias == "BULLISH" else -weight
                    for bias, (_, weight) in nearest.items())

    net = pattern_net + pivot_net
    score = max(-100.0, min(100.0, net * 40.0))
    if score >= 70:
        position = "STRONG BUY"
    elif score >= 30:
        position = "BUY"
    elif score <= -70:
        position = "STRONG SELL"
    elif score <= -30:
        position = "SELL"
    else:
        position = "NEUTRAL" if abs(score) >= 1 else "WAIT / UNASSESSED"

    pattern_count = len(family_scores)
    pivot_count = len(nearest)
    evidence_state = (
        "CONFLUENCE" if pattern_count and pivot_count and pattern_net * pivot_net > 0
        else "CONFLICT" if pattern_net and pivot_net and pattern_net * pivot_net < 0
        else "PATTERN" if pattern_count
        else "PIVOT" if pivot_count
        else "NO_EVIDENCE"
    )
    return {
        "score": round(score, 2),
        "position": position,
        "bullish_count": pattern_bull + sum(bias == "BULLISH" for bias in nearest),
        "bearish_count": pattern_bear + sum(bias == "BEARISH" for bias in nearest),
        "pattern_count": pattern_count,
        "pivot_count": pivot_count,
        "validated_count": len(validated_families),
        "evidence_state": evidence_state,
        "reason": (
            f"{pattern_count} pattern families and {pivot_count} nearby confirmed pivot zones; "
            "unvalidated evidence is provisional, not a trade authorization."
        ),
    }
