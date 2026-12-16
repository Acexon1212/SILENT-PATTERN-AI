"""Style-aware multi-timeframe pivot confluence and conditional trade geometry.

Levels are derived only from completed archive candles. This module does not
claim strategy profitability and never authorizes order execution.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from itertools import pairwise
from math import isfinite

from .market_structure import MarketStructureResult
from .models import Candle
from .pattern_signal import backtest_record_qualifies
from .pivot_points import PivotMethod, calculate_pivot_levels

STYLE_TIMEFRAMES = {
    "CLASSIC_INTRADAY": {"bias": "1h", "structure": "15m", "entry": "5m", "pivot": "15m"},
    "FAST_SCALPING": {"bias": "15m", "structure": "5m", "entry": "1m", "pivot": "5m"},
    "SLOWER_INTRADAY": {"bias": "1d", "structure": "4h", "entry": "30m", "pivot": "4h"},
}


def calculate_pivot_families(
    previous: Candle, *, period: str = "DAILY"
) -> list[dict[str, object]]:
    """Calculate all five pivot methods from one explicitly completed source bar.

    Delegate to the canonical hand-tested calculator so daily and intraday
    pivot families cannot drift to different formulas.
    """
    rows: list[dict[str, object]] = []
    field_names = (
        ("P", "pp"), ("R1", "r1"), ("R2", "r2"), ("R3", "r3"),
        ("S1", "s1"), ("S2", "s2"), ("S3", "s3"),
        ("R4", "r4"), ("S4", "s4"),
    )
    for method in PivotMethod:
        result = calculate_pivot_levels(previous, as_of=previous.closed_at, method=method)
        for label, attribute in field_names:
            price = getattr(result, attribute)
            if price is None or not isfinite(price) or price <= 0:
                continue
            rows.append({
                "family": method.value,
                "level": label,
                "price": round(price, 10),
                "period": period,
                "source_timeframe": previous.timeframe,
                "source_opened_at": previous.opened_at.isoformat(),
                "source_closed_at": previous.closed_at.isoformat(),
            })
    return rows


def _closed_at(candles: Sequence[Candle], as_of: datetime) -> list[Candle]:
    return [
        candle for candle in candles
        if candle.is_timezone_aware and candle.closed_at <= as_of
    ]


def _previous_completed_week(
    daily_candles: Sequence[Candle], *, as_of: datetime
) -> Candle | None:
    """Build a prior completed UTC week only when its daily coverage is adequate."""
    utc_as_of = as_of.astimezone(UTC)
    current_week = utc_as_of.date() - timedelta(days=utc_as_of.weekday())
    weeks: dict[date, list[Candle]] = {}
    for candle in _closed_at(daily_candles, as_of):
        day = candle.opened_at.astimezone(UTC).date()
        week_start = day - timedelta(days=day.weekday())
        if week_start < current_week:
            weeks.setdefault(week_start, []).append(candle)
    if not weeks:
        return None
    week_start = max(weeks)
    rows = sorted(weeks[week_start], key=lambda item: item.opened_at)
    crypto_prefixes = (
        "BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "LTC", "BNB", "AVAX", "DOT"
    )
    required_days = 7 if rows and rows[0].symbol.upper().startswith(crypto_prefixes) else 5
    unique_days = {row.opened_at.astimezone(UTC).date() for row in rows}
    if len(unique_days) < required_days:
        return None
    volumes = [row.volume for row in rows if row.volume is not None]
    return Candle(
        symbol=rows[0].symbol, timeframe="1w",
        opened_at=rows[0].opened_at, closed_at=rows[-1].closed_at,
        open=rows[0].open, high=max(row.high for row in rows),
        low=min(row.low for row in rows), close=rows[-1].close,
        volume=sum(volumes) if volumes else None,
    )


def build_style_pivot_levels(
    *,
    style: str,
    candles_by_timeframe: dict[str, Sequence[Candle]],
    as_of: datetime,
) -> list[dict[str, object]]:
    """Build all archived intraday pivot sets plus daily/weekly context.

    The selected style's configured period is the operative trigger set.
    Other available intraday periods, daily and weekly remain confluence and
    target context and cannot substitute for the operative set.
    """
    config = STYLE_TIMEFRAMES.get(style.upper())
    if config is None:
        return []
    levels: list[dict[str, object]] = []
    for timeframe in ("1m", "5m", "15m", "30m", "1h", "4h"):
        rows = _closed_at(candles_by_timeframe.get(timeframe, ()), as_of)
        if not rows:
            continue
        levels.extend(calculate_pivot_families(
            rows[-1], period=f"INTRADAY_{timeframe.upper()}"
        ))
    daily_rows = _closed_at(candles_by_timeframe.get("1d", ()), as_of)
    if daily_rows:
        levels.extend(calculate_pivot_families(daily_rows[-1], period="DAILY"))
        weekly = _previous_completed_week(daily_rows, as_of=as_of)
        if weekly is not None:
            levels.extend(calculate_pivot_families(weekly, period="WEEKLY"))
    return levels


def _atr_value(candles: Sequence[Candle], period: int = 14) -> float | None:
    if len(candles) < period + 1:
        return None
    rows = list(candles[-(period + 1):])
    ranges = [
        max(row.high - row.low, abs(row.high - previous.close), abs(row.low - previous.close))
        for previous, row in pairwise(rows)
    ]
    value = sum(ranges) / len(ranges)
    return value if isfinite(value) and value > 0 else None


def build_pivot_confluence_score(
    *,
    current_price: float,
    entry_candles: Sequence[Candle],
    bias: str,
    pivot_levels: Sequence[dict[str, object]],
    patterns: Sequence[dict[str, object]],
    structure_direction: str,
    pivot_timeframe: str,
) -> dict[str, object]:
    """Return an auditable multi-timeframe 0–100 evidence score, not probability."""
    atr = _atr_value(entry_candles)
    primary_period = f"INTRADAY_{pivot_timeframe.upper()}"
    if bias.upper() not in {"BULLISH", "BEARISH"}:
        return {
            "score": 0, "state": "WAIT_CONTEXT", "primary_period": primary_period,
            "reason": "No stable higher-timeframe directional bias is available.",
        }
    if atr is None or current_price <= 0:
        return {
            "score": 0, "state": "WAIT_DATA", "primary_period": primary_period,
            "reason": "ATR or current closed-candle price is unavailable.",
        }
    bullish = bias.upper() == "BULLISH"
    local = [row for row in pivot_levels if row.get("period") == primary_period]
    side = [
        row for row in local
        if (float(row["price"]) < current_price if bullish else float(row["price"]) > current_price)
    ]
    distances = [abs(current_price - float(row["price"])) for row in side]
    nearest = min(distances) if distances else None
    proximity = 0.0 if nearest is None else max(0.0, 1.0 - nearest / (2.0 * atr)) * 30.0
    nearby_local = [
        row for row in side
        if abs(current_price - float(row["price"])) <= 1.5 * atr
    ]
    primary_families = {str(row.get("family")) for row in nearby_local}
    family_agreement = min(1.0, len(primary_families) / 3.0) * 20.0

    # Other intraday periods act as independent context. Count each timeframe
    # once even if several pivot formulas cluster together on that period.
    context_radius = max(3.0 * atr, current_price * 0.001)
    intraday_periods = {
        str(row.get("period")) for row in pivot_levels
        if str(row.get("period", "")).startswith("INTRADAY_")
        and row.get("period") != primary_period
        and (float(row["price"]) < current_price if bullish else float(row["price"]) > current_price)
        and abs(current_price - float(row["price"])) <= context_radius
    }
    intraday_context = min(1.0, len(intraday_periods) / 3.0) * 15.0
    macro_periods = {
        str(row.get("period")) for row in pivot_levels
        if row.get("period") in {"DAILY", "WEEKLY"}
        and (float(row["price"]) < current_price if bullish else float(row["price"]) > current_price)
        and abs(current_price - float(row["price"])) <= context_radius
    }
    macro_context = min(1.0, len(macro_periods) / 2.0) * 10.0
    matching = {
        str(row.get("type")) for row in patterns
        if row.get("direction") == bias and row.get("status") in {"CONFIRMED", "ACTIVE"}
    }
    opposing = {
        str(row.get("type")) for row in patterns
        if row.get("direction") in {"BULLISH", "BEARISH"}
        and row.get("direction") != bias and row.get("status") in {"CONFIRMED", "ACTIVE"}
    }
    pattern_score = (
        15.0 * len(matching) / (len(matching) + len(opposing))
        if matching or opposing else 0.0
    )
    structure_score = 10.0 if structure_direction.upper() == bias.upper() else 0.0
    components = {
        "operative_pivot_proximity": round(proximity, 2),
        "operative_family_agreement": round(family_agreement, 2),
        "other_intraday_pivot_alignment": round(intraday_context, 2),
        "daily_weekly_context": round(macro_context, 2),
        "confirmed_pattern_alignment": round(pattern_score, 2),
        "market_structure_alignment": structure_score,
    }
    score = round(sum(components.values()), 2)
    return {
        "score": score,
        "state": (
            "STRONG_CONFLUENCE" if score >= 75
            else "BUILDING" if score >= 50
            else "WEAK_CONFLUENCE"
        ),
        "primary_period": primary_period,
        "atr": round(atr, 10),
        "nearest_local_pivot_distance_atr": round(nearest / atr, 3) if nearest is not None else None,
        "distinct_operative_families": sorted(primary_families),
        "aligned_intraday_periods": sorted(intraday_periods),
        "aligned_macro_periods": sorted(macro_periods),
        "matching_pattern_families": sorted(matching),
        "opposing_pattern_families": sorted(opposing),
        "components": components,
        "methodology": (
            "Heuristic multi-timeframe evidence score, not probability or validated performance. "
            "Confirmed candles only; each supporting timeframe is counted once."
        ),
    }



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
    validation_registry: Mapping[str, Mapping[str, object]] | None = None,
    validated_pattern_signal: bool = False,
    pivot_confluence_score: float | None = None,
    minimum_pivot_confluence: float = 50.0,
    minimum_target_separation_r: float = 0.25,
) -> dict[str, object]:
    """Build a conditional plan or a clearly separated provisional research plan."""
    normalized = style.upper()
    config = STYLE_TIMEFRAMES.get(normalized)
    if config is None:
        return {"status": "WAIT", "reason": "Unknown trading style."}
    stale = stale_timeframes or set()
    required = {config["bias"], config["structure"], config["entry"], config["pivot"]}
    missing = [
        tf for tf in required
        if len(candles_by_timeframe.get(tf, ())) < 20 or tf in stale
    ]
    if missing:
        return {
            "status": "WAIT",
            "reason": "Missing, insufficient or stale required timeframe archive: " + ", ".join(sorted(missing)),
            "timeframes": config,
            "pivot_levels": list(pivot_levels),
        }
    bias = _structure_direction(structures.get(config["bias"]))
    structure = _structure_direction(structures.get(config["structure"]))
    entry_structure = structures.get(config["entry"])
    if bias not in {"BULLISH", "BEARISH"} or structure != bias:
        return {
            "status": "WAIT", "reason": "Higher-timeframe bias and structure are not aligned.",
            "timeframes": config, "mtf": {"bias": bias, "structure": structure},
            "pivot_levels": list(pivot_levels),
        }
    if pivot_confluence_score is None or not isfinite(pivot_confluence_score) or (
        pivot_confluence_score < minimum_pivot_confluence
    ):
        return {
            "status": "WAIT",
            "reason": (
                "Multi-timeframe pivot confluence is below "
                + str(minimum_pivot_confluence)
                + "/100 or has not been assessed; no conditional plan is issued."
            ),
            "timeframes": config, "mtf": {"bias": bias, "structure": structure},
            "pivot_confluence_score": pivot_confluence_score,
            "pivot_levels": list(pivot_levels),
        }
    registry = validation_registry or {}
    candidates = [
        pattern for pattern in patterns
        if pattern.get("direction") == bias
        and pattern.get("status") in {"CONFIRMED", "ACTIVE"}
    ]
    if not candidates:
        return {
            "status": "WAIT",
            "reason": "No confirmed closed-candle entry pattern agrees with the higher-timeframe bias.",
            "timeframes": config, "mtf": {"bias": bias, "structure": structure},
            "pivot_confluence_score": pivot_confluence_score,
            "pivot_levels": list(pivot_levels),
        }
    validated_candidates = [
        pattern for pattern in candidates
        if backtest_record_qualifies(registry.get(str(pattern.get("type", "")).upper()))
    ]
    qualified = bool(validated_pattern_signal and validated_candidates)
    plan_status = "CONDITIONAL" if qualified else "PROVISIONAL"
    entry_candles = list(candles_by_timeframe[config["entry"]])
    current = entry_candles[-1].close
    atr = _atr_value(entry_candles)
    if atr is None:
        return {
            "status": "WAIT", "reason": "Execution ATR is unavailable for stop and pivot-distance checks.",
            "timeframes": config, "mtf": {"bias": bias, "structure": structure},
        }
    if entry_structure is None or not entry_structure.swings:
        return {
            "status": "WAIT", "reason": "Execution timeframe has no confirmed structural swings.",
            "timeframes": config, "mtf": {"bias": bias, "structure": structure},
            "pivot_levels": list(pivot_levels),
        }
    recent_highs = [s.price for s in entry_structure.swings if s.kind == "HIGH"][-4:]
    recent_lows = [s.price for s in entry_structure.swings if s.kind == "LOW"][-4:]
    if not recent_highs or not recent_lows:
        return {
            "status": "WAIT", "reason": "Premium/discount needs confirmed swing highs and lows.",
            "timeframes": config, "mtf": {"bias": bias, "structure": structure},
        }
    dealing_high = max(recent_highs)
    dealing_low = min(recent_lows)
    equilibrium = (dealing_high + dealing_low) / 2
    location = "DISCOUNT" if current <= equilibrium else "PREMIUM"
    if (bias == "BULLISH" and location != "DISCOUNT") or (
        bias == "BEARISH" and location != "PREMIUM"
    ):
        return {
            "status": "WAIT",
            "reason": "Price is not in the directional premium/discount half of the confirmed dealing range.",
            "timeframes": config, "mtf": {"bias": bias, "structure": structure},
            "premium_discount": {"location": location, "equilibrium": equilibrium,
                                 "high": dealing_high, "low": dealing_low},
            "pivot_levels": list(pivot_levels),
        }

    primary_period = f"INTRADAY_{config['pivot'].upper()}"
    local_pivots = [row for row in pivot_levels if row.get("period") == primary_period]
    if not local_pivots:
        return {
            "status": "WAIT",
            "reason": f"No verified {config['pivot']} operative pivot set is available; daily pivots are context only for this style.",
            "timeframes": config, "mtf": {"bias": bias, "structure": structure},
            "pivot_levels": list(pivot_levels),
        }
    local_radius = max(atr * 2.5, current * 0.00015)
    if bias == "BULLISH":
        nearby_local_supports = [
            float(row["price"]) for row in local_pivots
            if float(row["price"]) < current and current - float(row["price"]) <= local_radius
        ]
        if not nearby_local_supports:
            return {
                "status": "WAIT",
                "reason": f"No nearby {config['pivot']} pivot support confirms the bullish entry area.",
                "timeframes": config, "mtf": {"bias": bias, "structure": structure},
                "pivot_levels": list(pivot_levels),
            }
        structural_supports = [
            swing.price for swing in entry_structure.swings
            if swing.kind == "LOW" and swing.price < current
        ]
        stops = structural_supports + [
            float(row["price"]) for row in local_pivots if float(row["price"]) < current
        ]
        if not stops:
            return {
                "status": "WAIT",
                "reason": "No confirmed support or local pivot below entry can define invalidation.",
                "timeframes": config, "mtf": {"bias": bias, "structure": structure},
            }
        stop = max(stops) - atr * 0.12
        targets = [
            float(row["price"]) for row in pivot_levels if float(row["price"]) > current
        ] + [
            swing.price for swing in entry_structure.swings
            if swing.kind == "HIGH" and swing.price > current
        ]
        ordered = sorted({
            value for value in targets
            if (value - current) / (current - stop) >= 1.0
        })
    else:
        nearby_local_resistances = [
            float(row["price"]) for row in local_pivots
            if float(row["price"]) > current and float(row["price"]) - current <= local_radius
        ]
        if not nearby_local_resistances:
            return {
                "status": "WAIT",
                "reason": f"No nearby {config['pivot']} pivot resistance confirms the bearish entry area.",
                "timeframes": config, "mtf": {"bias": bias, "structure": structure},
                "pivot_levels": list(pivot_levels),
            }
        structural_resistances = [
            swing.price for swing in entry_structure.swings
            if swing.kind == "HIGH" and swing.price > current
        ]
        stops = structural_resistances + [
            float(row["price"]) for row in local_pivots if float(row["price"]) > current
        ]
        if not stops:
            return {
                "status": "WAIT",
                "reason": "No confirmed resistance or local pivot above entry can define invalidation.",
                "timeframes": config, "mtf": {"bias": bias, "structure": structure},
            }
        stop = min(stops) + atr * 0.12
        targets = [
            float(row["price"]) for row in pivot_levels if float(row["price"]) < current
        ] + [
            swing.price for swing in entry_structure.swings
            if swing.kind == "LOW" and swing.price < current
        ]
        ordered = sorted({
            value for value in targets
            if (current - value) / (stop - current) >= 1.0
        }, reverse=True)
    risk = abs(current - stop)
    if risk > 0:
        # Different pivot families/timeframes can print nearly identical prices.
        # Treat targets closer than 0.25R as one practical target cluster so TP2
        # represents a meaningfully separate objective rather than false precision.
        minimum_target_gap = risk * minimum_target_separation_r
        separated: list[float] = []
        for target in ordered:
            if not separated or abs(target - separated[-1]) >= minimum_target_gap:
                separated.append(target)
        ordered = separated
    if len(ordered) < 2 or risk <= 0:
        return {
            "status": "WAIT",
            "reason": "Two distinct structural or multi-period pivot targets with at least 1R are unavailable.",
            "timeframes": config, "mtf": {"bias": bias, "structure": structure},
            "pivot_levels": list(pivot_levels),
        }
    tp1, tp2 = ordered[0], ordered[1]
    rr1 = abs(tp1 - current) / risk
    rr2 = abs(tp2 - current) / risk
    if rr1 < 1.0 or rr2 <= rr1:
        return {
            "status": "WAIT", "reason": "Target geometry failed reward-to-risk ordering.",
            "timeframes": config, "mtf": {"bias": bias, "structure": structure},
        }
    return {
        "status": plan_status, "direction": bias, "entry": current, "tp1": tp1,
        "tp2": tp2, "sl": stop, "risk_reward_1": round(rr1, 2),
        "risk_reward_2": round(rr2, 2), "timeframes": config,
        "mtf": {"bias": bias, "structure": structure, "entry": bias},
        "entry_pattern": candidates[0].get("name"),
        "validated_pattern_families": sorted({
            str(pattern.get("type")) for pattern in validated_candidates
        }),
        "signal_qualification": "STRATEGY_BACKTEST_VALIDATED" if qualified else "PROVISIONAL_ONLY",
        "pivot_families": sorted({str(row["family"]) for row in local_pivots}),
        "pivot_primary_period": primary_period,
        "pivot_confluence_score": round(float(pivot_confluence_score), 2),
        "pivot_context_periods": sorted({
            str(row.get("period")) for row in pivot_levels
            if row.get("period") in {"DAILY", "WEEKLY"}
        }),
        "premium_discount": {"location": location, "equilibrium": equilibrium,
                             "high": dealing_high, "low": dealing_low},
        "note": (
            f"{'Backtest-qualified conditional' if qualified else 'PROVISIONAL / NOT STRATEGY-VALIDATED'} "
            f"research levels from {config['pivot']} pivots, confirmed entry structure and "
            "available multi-timeframe context. These are not orders or a performance claim."
        ),
    }


def calculate_market_context(
    candles: Sequence[Candle],
    structure: MarketStructureResult,
    *,
    bins: int = 24,
    period: int = 14,
) -> dict[str, object]:
    """Calculate non-authorizing ADX/DMI and candle-volume context proxies."""
    if len(candles) < period + 2:
        return {"status": "WAIT", "reason": "Insufficient closed candles for ADX/DMI context."}
    true_ranges: list[float] = []
    plus_dm: list[float] = []
    minus_dm: list[float] = []
    for previous, current in pairwise(candles):
        up = current.high - previous.high
        down = previous.low - current.low
        plus_dm.append(up if up > down and up > 0 else 0.0)
        minus_dm.append(down if down > up and down > 0 else 0.0)
        true_ranges.append(max(
            current.high - current.low,
            abs(current.high - previous.close),
            abs(current.low - previous.close),
        ))
    tr = sum(true_ranges[-period:]) / period
    plus = sum(plus_dm[-period:]) / period
    minus = sum(minus_dm[-period:]) / period
    plus_di = 100 * plus / tr if tr else 0.0
    minus_di = 100 * minus / tr if tr else 0.0
    dx_values: list[float] = []
    for end in range(period, len(candles)):
        start = end - period
        local_tr = sum(true_ranges[start:end])
        local_plus = sum(plus_dm[start:end])
        local_minus = sum(minus_dm[start:end])
        pdi = 100 * local_plus / local_tr if local_tr else 0.0
        mdi = 100 * local_minus / local_tr if local_tr else 0.0
        denominator = pdi + mdi
        dx_values.append(100 * abs(pdi - mdi) / denominator if denominator else 0.0)
    adx = sum(dx_values[-period:]) / min(period, len(dx_values)) if dx_values else 0.0

    volume_rows = []
    for candle in candles:
        volume = candle.volume if candle.volume is not None else candle.tick_volume
        if volume is not None and volume > 0:
            volume_rows.append((candle, volume))
    flow: dict[str, object] = {
        "status": "AVAILABLE" if volume_rows else "UNAVAILABLE",
        "volume_profile_method": "CANDLE_TYPICAL_PRICE_PROXY",
        "cvd_method": "CANDLE_BODY_DIRECTIONAL_VOLUME_PROXY",
        "cvd_is_true_orderflow": False,
        "anchored_vwap_method": "CONFIRMED_SWING_ANCHOR",
    }
    if volume_rows:
        low = min(row.low for row, _ in volume_rows)
        high = max(row.high for row, _ in volume_rows)
        width = max((high - low) / max(bins, 1), 1e-12)
        profile = [0.0] * max(bins, 1)
        cvd = 0.0
        total = 0.0
        for candle, volume in volume_rows:
            typical = (candle.high + candle.low + candle.close) / 3
            index = min(len(profile) - 1, max(0, int((typical - low) / width)))
            profile[index] += volume
            total += volume
            if candle.close > candle.open:
                cvd += volume
            elif candle.close < candle.open:
                cvd -= volume
        poc_index = max(range(len(profile)), key=profile.__getitem__)
        flow.update({
            "volume_total": total,
            "poc": low + (poc_index + 0.5) * width,
            "cvd_proxy": cvd,
            "cvd_proxy_percent": 100 * cvd / total if total else 0.0,
            "volume_source": sorted({
                row.volume_source or ("PROVIDER_REPORTED" if row.volume is not None else "TICK_COUNT")
                for row, _ in volume_rows
            }),
        })
        anchor_kind = "LOW" if structure.regime == "BULLISH" else "HIGH"
        anchors = [point for point in structure.swings if point.kind == anchor_kind]
        if anchors:
            anchor = anchors[-1]
            start = anchor.pivot_index
            weighted = [
                (row.high + row.low + row.close) / 3 * volume
                for index, (row, volume) in enumerate(volume_rows)
                if candles.index(row) >= start
            ]
            anchor_volume = [
                volume for row, volume in volume_rows if candles.index(row) >= start
            ]
            denominator = sum(anchor_volume)
            flow["anchored_vwap"] = sum(weighted) / denominator if denominator else None
            flow["anchor_kind"] = anchor_kind
            flow["anchor_time"] = anchor.pivot_opened_at.isoformat()
        else:
            flow["anchored_vwap"] = None
    else:
        flow["reason"] = "Provider volume or tick volume is unavailable; no volume profile, CVD proxy or anchored VWAP was fabricated."
    return {
        "adx": round(adx, 2),
        "plus_di": round(plus_di, 2),
        "minus_di": round(minus_di, 2),
        "dmi_bias": "BULLISH" if plus_di > minus_di else "BEARISH" if minus_di > plus_di else "NEUTRAL",
        "trend_strength_context_only": "STRONGER" if adx >= 25 else "WEAK_OR_RANGE",
        "flow": flow,
        "limitations": [
            "ADX/DMI are context only and do not authorize entries.",
            "CVD is a candle-body directional-volume proxy, not exchange trade-level delta.",
            "POC is a candle typical-price volume proxy, not tick-level volume-at-price.",
        ],
    }
