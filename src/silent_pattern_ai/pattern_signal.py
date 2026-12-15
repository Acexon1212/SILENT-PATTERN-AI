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
