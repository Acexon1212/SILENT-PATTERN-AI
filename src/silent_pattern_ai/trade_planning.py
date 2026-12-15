"""Style-aware multi-timeframe pivot confluence and conditional trade geometry.

Levels are derived only from completed archive candles. This module does not
claim strategy profitability and never authorizes order execution.
"""
from __future__ import annotations

from collections.abc import Sequence
from math import isfinite

from .models import Candle
from .market_structure import MarketStructureResult


STYLE_TIMEFRAMES = {
    "CLASSIC_INTRADAY": {"bias": "1h", "structure": "15m", "entry": "5m"},
    "FAST_SCALPING": {"bias": "15m", "structure": "5m", "entry": "1m"},
    "SLOWER_INTRADAY": {"bias": "1d", "structure": "4h", "entry": "30m"},
}


def calculate_pivot_families(previous: Candle) -> list[dict[str, object]]:
    """Calculate Classic, Fibonacci, Camarilla, Woodie and DeMark pivots."""
    high, low, close, open_price = previous.high, previous.low, previous.close, previous.open
    span = high - low
    if span <= 0:
        return []
    classic = (high + low + close) / 3
    fib = (high + low + close) / 3
    woodie = (high + low + 2 * close) / 4
    x = (2 * high + low + close) if close > open_price else (
        (high + 2 * low + close) if close < open_price else high + low + 2 * close
    )
    demark = x / 4
    families = {
        "CLASSIC": {"P": classic, "R1": 2 * classic - low, "S1": 2 * classic - high,
                    "R2": classic + span, "S2": classic - span},
        "FIBONACCI": {"P": fib, "R1": fib + .382 * span, "S1": fib - .382 * span,
                      "R2": fib + .618 * span, "S2": fib - .618 * span,
                      "R3": fib + span, "S3": fib - span},
        "CAMARILLA": {"P": close, "R1": close + span * 1.1 / 12,
                      "S1": close - span * 1.1 / 12,
                      "R2": close + span * 1.1 / 6, "S2": close - span * 1.1 / 6,
                      "R3": close + span * 1.1 / 4, "S3": close - span * 1.1 / 4,
                      "R4": close + span * 1.1 / 2, "S4": close - span * 1.1 / 2},
        "WOODIE": {"P": woodie, "R1": 2 * woodie - low, "S1": 2 * woodie - high,
                   "R2": woodie + span, "S2": woodie - span},
        "DEMARK": {"P": demark, "R1": x / 2 - low, "S1": x / 2 - high},
    }
    return [
        {"family": family, "level": name, "price": round(price, 10)}
        for family, levels in families.items() for name, price in levels.items()
        if isfinite(price) and price > 0
    ]


def _structure_direction(result: MarketStructureResult | None) -> str:
    if result is None:
        return "UNKNOWN"
    if result.breaks:
        return result.breaks[-1].direction
    return result.regime if result.regime in {"BULLISH", "BEARISH"} else "UNKNOWN"


def build_style_trade_plan(
    *,
    style: str,
    candles_by_timeframe: dict[str, Sequence[Candle]],
    structures: dict[str, MarketStructureResult],
    patterns: Sequence[dict[str, object]],
    pivot_levels: Sequence[dict[str, object]],
    stale_timeframes: set[str] | None = None,
) -> dict[str, object]:
    """Build a conditional plan only when style, structure, pivots and R:R agree."""
    normalized = style.upper()
    config = STYLE_TIMEFRAMES.get(normalized)
    if config is None:
        return {"status": "WAIT", "reason": "Unknown trading style."}
    stale = stale_timeframes or set()
    missing = [tf for tf in set(config.values()) | {"1d"}
               if (len(candles_by_timeframe.get(tf, ())) < (1 if tf == "1d" else 20))
               or tf in stale]
    if missing:
        return {"status": "WAIT", "reason": "Missing, insufficient or stale timeframe archive: "
                + ", ".join(missing), "timeframes": config, "pivot_levels": list(pivot_levels)}
    bias = _structure_direction(structures.get(config["bias"]))
    structure = _structure_direction(structures.get(config["structure"]))
    entry_structure = structures.get(config["entry"])
    if bias not in {"BULLISH", "BEARISH"} or structure != bias:
        return {"status": "WAIT", "reason": "Higher-timeframe bias and structure are not aligned.",
                "timeframes": config, "mtf": {"bias": bias, "structure": structure},
                "pivot_levels": list(pivot_levels)}
    candidates = [p for p in patterns if p.get("direction") == bias and
                  p.get("status") in {"CONFIRMED", "ACTIVE"}]
    if not candidates:
        return {"status": "WAIT", "reason": "No confirmed closed-candle entry pattern agrees with the higher-timeframe bias.",
                "timeframes": config, "mtf": {"bias": bias, "structure": structure},
                "pivot_levels": list(pivot_levels)}
    entry_candles = list(candles_by_timeframe[config["entry"]])
    current = entry_candles[-1].close
    if entry_structure is None or not entry_structure.swings:
        return {"status": "WAIT", "reason": "Execution timeframe has no confirmed structural swings.",
                "timeframes": config, "mtf": {"bias": bias, "structure": structure},
                "pivot_levels": list(pivot_levels)}
    recent_highs = [s.price for s in entry_structure.swings if s.kind == "HIGH"][-4:]
    recent_lows = [s.price for s in entry_structure.swings if s.kind == "LOW"][-4:]
    if not recent_highs or not recent_lows:
        return {"status": "WAIT", "reason": "Premium/discount needs confirmed swing highs and lows.",
                "timeframes": config, "mtf": {"bias": bias, "structure": structure}}
    dealing_high = max(recent_highs)
    dealing_low = min(recent_lows)
    equilibrium = (dealing_high + dealing_low) / 2
    location = "DISCOUNT" if current <= equilibrium else "PREMIUM"
    if (bias == "BULLISH" and location != "DISCOUNT") or (
        bias == "BEARISH" and location != "PREMIUM"
    ):
        return {"status": "WAIT", "reason": "Price is not in the directional premium/discount half of the confirmed dealing range.",
                "timeframes": config, "mtf": {"bias": bias, "structure": structure},
                "premium_discount": {"location": location, "equilibrium": equilibrium,
                                     "high": dealing_high, "low": dealing_low}}
    if bias == "BULLISH":
        nearby_pivot_supports = [
            float(p["price"]) for p in pivot_levels
            if str(p["level"]).startswith("S") and float(p["price"]) < current
            and (current - float(p["price"])) / current <= 0.005
        ]
        if not nearby_pivot_supports:
            return {"status": "WAIT", "reason": "No nearby daily pivot support confirms the bullish entry area.",
                    "timeframes": config, "mtf": {"bias": bias, "structure": structure},
                    "pivot_levels": list(pivot_levels)}
        supports = [s.price for s in entry_structure.swings if s.kind == "LOW" and s.price < current]
        supports += [float(p["price"]) for p in pivot_levels
                     if str(p["level"]).startswith("S") and float(p["price"]) < current]
        stops = [v for v in supports if v < current]
        if not stops:
            return {"status": "WAIT", "reason": "No confirmed support or pivot below entry can define invalidation.",
                    "timeframes": config, "mtf": {"bias": bias, "structure": structure}}
        stop = max(stops)
        risk = current - stop
        targets = sorted({float(p["price"]) for p in pivot_levels
                          if str(p["level"]).startswith("R") and float(p["price"]) > current})
        targets += sorted({s.price for s in entry_structure.swings
                           if s.kind == "HIGH" and s.price > current})
        targets = sorted(set(v for v in targets if v > current))
        ordered = [v for v in targets if (v - current) / risk >= 1.0]
    else:
        nearby_pivot_resistances = [
            float(p["price"]) for p in pivot_levels
            if str(p["level"]).startswith("R") and float(p["price"]) > current
            and (float(p["price"]) - current) / current <= 0.005
        ]
        if not nearby_pivot_resistances:
            return {"status": "WAIT", "reason": "No nearby daily pivot resistance confirms the bearish entry area.",
                    "timeframes": config, "mtf": {"bias": bias, "structure": structure},
                    "pivot_levels": list(pivot_levels)}
        resistances = [s.price for s in entry_structure.swings if s.kind == "HIGH" and s.price > current]
        resistances += [float(p["price"]) for p in pivot_levels
                        if str(p["level"]).startswith("R") and float(p["price"]) > current]
        stops = [v for v in resistances if v > current]
        if not stops:
            return {"status": "WAIT", "reason": "No confirmed resistance or pivot above entry can define invalidation.",
                    "timeframes": config, "mtf": {"bias": bias, "structure": structure}}
        stop = min(stops)
        risk = stop - current
        targets = sorted({float(p["price"]) for p in pivot_levels
                          if str(p["level"]).startswith("S") and float(p["price"]) < current}, reverse=True)
        targets += sorted({s.price for s in entry_structure.swings
                           if s.kind == "LOW" and s.price < current}, reverse=True)
        ordered = [v for v in sorted(set(targets), reverse=True) if (current - v) / risk >= 1.0]
    if len(ordered) < 2 or risk <= 0:
        return {"status": "WAIT", "reason": "Two distinct structural or pivot targets with at least 1R are unavailable.",
                "timeframes": config, "mtf": {"bias": bias, "structure": structure},
                "pivot_levels": list(pivot_levels)}
    tp1, tp2 = ordered[0], ordered[1]
    rr1 = abs(tp1 - current) / risk
    rr2 = abs(tp2 - current) / risk
    if rr1 < 1.0 or rr2 <= rr1:
        return {"status": "WAIT", "reason": "Target geometry failed reward-to-risk ordering.",
                "timeframes": config, "mtf": {"bias": bias, "structure": structure}}
    return {
        "status": "CONDITIONAL", "direction": bias, "entry": current, "tp1": tp1,
        "tp2": tp2, "sl": stop, "risk_reward_1": round(rr1, 2),
        "risk_reward_2": round(rr2, 2), "timeframes": config,
        "mtf": {"bias": bias, "structure": structure, "entry": bias},
        "entry_pattern": candidates[0].get("name"),
        "pivot_families": sorted({str(p["family"]) for p in pivot_levels}),
        "premium_discount": {"location": location, "equilibrium": equilibrium,
                             "high": dealing_high, "low": dealing_low},
        "note": "Conditional research levels from confirmed archive structure and prior completed daily pivots; not orders.",
    }
