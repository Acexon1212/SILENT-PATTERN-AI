from __future__ import annotations

import os
from datetime import UTC, datetime
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from silent_pattern_ai.candlestick import CandlestickPatternDetector
from silent_pattern_ai.detectors import EvaluationContext
from silent_pattern_ai.harmonics import detect_harmonic_patterns
from silent_pattern_ai.institutional import detect_fair_value_gaps, detect_order_blocks
from silent_pattern_ai.market_structure import analyze_market_structure
from silent_pattern_ai.pattern_signal import (
    build_evidence_meter,
    build_pattern_signal,
)
from silent_pattern_ai.supabase_archive import SupabaseArchiveError, SupabaseArchiveReader
from silent_pattern_ai.trade_planning import (
    STYLE_TIMEFRAMES,
    build_pivot_confluence_score,
    build_style_pivot_levels,
    build_style_trade_plan,
    calculate_market_context,
)

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_PUBLISHABLE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
ALLOWED_ORIGINS = [
    "https://acexon1212.github.io",
]

app = FastAPI(title="SILENT-PATTERN-AI API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


class ScanRequest(BaseModel):
    symbol: str = Field(min_length=2, max_length=32)
    timeframe: str = Field(min_length=2, max_length=8)
    limit: int = Field(default=500, ge=20, le=1000)
    trading_style: str = Field(default="CLASSIC_INTRADAY", min_length=3, max_length=32)


def authenticated_user(token: str) -> dict:
    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        raise HTTPException(status_code=503, detail="API Supabase configuration is incomplete.")
    request = Request(
        SUPABASE_URL + "/auth/v1/user",
        headers={
            "apikey": SUPABASE_PUBLISHABLE_KEY,
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=10) as response:
            import json
            user = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise HTTPException(status_code=401, detail="Supabase session is invalid or expired.") from exc
        raise HTTPException(status_code=502, detail="Supabase authentication could not be checked.") from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Supabase authentication service is unreachable.") from exc
    if not isinstance(user, dict) or not user.get("id"):
        raise HTTPException(status_code=401, detail="Supabase did not return an authenticated user.")
    return user


def timeframe_seconds(timeframe: str) -> int:
    units = {"m": 60, "h": 3600, "d": 86400}
    try:
        return int(timeframe[:-1]) * units[timeframe[-1]]
    except (KeyError, ValueError, IndexError):
        raise HTTPException(status_code=422, detail="Unsupported timeframe.")


def archive_provider_matches(rows, expected_provider: str) -> bool:
    """Prevent cross-provider candle mixing across the multi-timeframe scan."""
    providers = {item.provider for item in rows}
    return bool(rows) and len(providers) == 1 and providers == {expected_provider}


@app.get("/healthz")
def healthz():
    configured = bool(SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY)
    return {"status": "ok" if configured else "configuration_required", "service": "silent-pattern-ai-api"}


@app.post("/v1/scan")
def scan_patterns(
    payload: ScanRequest,
    authorization: str | None = Header(default=None),
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="A signed-in SILENT CORE session is required.")
    token = authorization[7:].strip()
    if not token:
        raise HTTPException(status_code=401, detail="A valid bearer token is required.")

    authenticated_user(token)
    reader = SupabaseArchiveReader(SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, token)
    symbol = payload.symbol.strip().upper()
    trading_style = payload.trading_style.strip().upper()
    style_frames = STYLE_TIMEFRAMES.get(trading_style)
    if style_frames is None:
        raise HTTPException(status_code=422, detail="Unsupported trading style.")
    timeframe = style_frames["entry"]
    # Pull every CORE-archived pivot period for context. Only the style's
    # configured pivot timeframe is operative; missing optional periods do not
    # block a setup when its required context / structure / entry frames exist.
    requested_frames = sorted(
        set(style_frames.values()) | {"1m", "5m", "15m", "30m", "1h", "4h", "1d"}
    )
    archives = {}
    archive_errors = {}
    for frame in requested_frames:
        try:
            archives[frame] = reader.fetch_closed_candles(symbol, frame, limit=payload.limit)
        except ValueError as exc:
            archive_errors[frame] = str(exc)
        except SupabaseArchiveError:
            archive_errors[frame] = "Could not read this timeframe from the authenticated CORE archive."
    archived = archives.get(timeframe, [])
    if not archived:
        return {
            "status": "WAIT_DATA", "symbol": symbol, "timeframe": timeframe,
            "trading_style": trading_style, "timeframes": style_frames,
            "candle_count": 0, "patterns": [], "market_structure": None,
            "trade_plan": {"status": "WAIT", "reason": archive_errors.get(timeframe, "No closed candles are archived for the selected execution timeframe.")},
            "reasons": [archive_errors.get(timeframe, "No closed candles are archived for the selected execution timeframe.")],
        }

    source_pairs = {(item.provider, item.feed) for item in archived}
    if len(source_pairs) > 1:
        return {
            "status": "WAIT_DATA", "symbol": symbol, "timeframe": timeframe,
            "candle_count": len(archived), "patterns": [], "market_structure": None,
            "reasons": ["The selected archive series mixes provider/feed sources. No cross-source pattern scan was run."],
        }

    entry_provider = archived[0].provider
    candles = tuple(item.candle for item in archived)
    if not candles:
        return {
            "status": "WAIT_DATA", "symbol": symbol, "timeframe": timeframe,
            "candle_count": 0, "patterns": [], "market_structure": None,
            "reasons": ["No confirmed closed candles are available for this series."],
        }

    as_of = candles[-1].closed_at
    context = EvaluationContext(symbol, timeframe, as_of, candles)
    patterns: list[dict] = []

    for evidence in CandlestickPatternDetector().detect(context):
        previous, current = candles[-2:]
        patterns.append({
            "type": "CANDLESTICK",
            "name": evidence.pattern_name,
            "direction": "BULLISH" if evidence.pattern_name.startswith("Bullish") else "BEARISH",
            "status": evidence.status.value,
            "formed_at": previous.opened_at.isoformat(),
            "confirmed_at": evidence.observed_at.isoformat(),
            "lower": min(previous.open, previous.close, current.open, current.close),
            "upper": max(previous.open, previous.close, current.open, current.close),
            "evidence": list(evidence.evidence),
            "limitations": list(evidence.limitations),
            "detector_id": evidence.detector_id,
            "detector_version": evidence.detector_version,
        })

    gaps = detect_fair_value_gaps(candles, as_of=as_of)
    for gap in gaps:
        patterns.append({
            "type": "FAIR_VALUE_GAP", "name": gap.direction.replace("_", " ") + " FVG",
            "direction": gap.direction, "status": gap.status,
            "formed_at": gap.formed_at.isoformat(),
            "confirmed_at": gap.confirmed_at.isoformat(),
            "first_touch_at": gap.first_touch_at.isoformat() if gap.first_touch_at else None,
            "lower": gap.lower, "upper": gap.upper,
            "detector_id": "native.institutional.fvg",
        })

    blocks = detect_order_blocks(candles, as_of=as_of)
    for block in blocks:
        patterns.append({
            "type": "ORDER_BLOCK", "name": block.direction.replace("_", " ") + " Order Block",
            "direction": block.direction, "status": block.status,
            "formed_at": block.source_candle_at.isoformat(),
            "confirmed_at": block.confirmed_at.isoformat(),
            "lower": block.lower, "upper": block.upper,
            "displacement_ratio": block.displacement_ratio,
            "detector_id": "native.institutional.order-block",
        })

    structure = analyze_market_structure(candles, as_of=as_of)
    structures_by_timeframe = {timeframe: structure}
    candles_by_timeframe = {timeframe: candles}
    stale_timeframes = set()
    for frame, rows in archives.items():
        rows = [item for item in rows if item.candle.closed_at <= as_of]
        archives[frame] = rows
        if not rows:
            continue
        frame_sources = {(item.provider, item.feed) for item in rows}
        if len(frame_sources) > 1:
            archive_errors[frame] = "This timeframe mixes provider/feed sources."
            archives[frame] = []
            continue
        if not archive_provider_matches(rows, entry_provider):
            archive_errors[frame] = (
                "This timeframe uses a different provider from the execution series; "
                "cross-provider pivot confluence was rejected."
            )
            archives[frame] = []
            continue
        frame_age = max(0.0, (datetime.now(UTC) - rows[-1].observed_at).total_seconds())
        if frame_age > timeframe_seconds(frame) * 3:
            stale_timeframes.add(frame)
        frame_candles = tuple(item.candle for item in rows)
        candles_by_timeframe[frame] = frame_candles
        if len(rows) < 20:
            continue
        structures_by_timeframe[frame] = analyze_market_structure(
            frame_candles, as_of=frame_candles[-1].closed_at
        )
    for event in structure.breaks:
        patterns.append({
            "type": "STRUCTURE_BREAK", "name": event.kind,
            "direction": event.direction, "status": "CONFIRMED",
            "confirmed_at": event.occurred_at.isoformat(),
            "lower": event.level, "upper": event.level,
            "detector_id": "native.market-structure",
        })

    harmonics = detect_harmonic_patterns(structure.swings, as_of=as_of)
    for harmonic in harmonics:
        patterns.append({
            "type": "HARMONIC", "name": harmonic.name,
            "direction": harmonic.direction, "status": "CONFIRMED",
            "formed_at": harmonic.d_at.isoformat(),
            "confirmed_at": harmonic.confirmed_at.isoformat(),
            "lower": min(harmonic.x_price, harmonic.a_price, harmonic.b_price,
                         harmonic.c_price, harmonic.d_price),
            "upper": max(harmonic.x_price, harmonic.a_price, harmonic.b_price,
                         harmonic.c_price, harmonic.d_price),
            "points": [
                {"label": label, "time": stamp.isoformat(), "price": price}
                for label, stamp, price in (
                    ("X", harmonic.x_at, harmonic.x_price),
                    ("A", harmonic.a_at, harmonic.a_price),
                    ("B", harmonic.b_at, harmonic.b_price),
                    ("C", harmonic.c_at, harmonic.c_price),
                    ("D", harmonic.d_at, harmonic.d_price),
                )
            ],
            "ratios": dict(zip(harmonic.ratio_names, harmonic.ratios, strict=True)),
            "detector_id": "native.harmonic." + harmonic.name.lower(),
        })

    latest = archived[-1]
    age_seconds = max(0.0, (datetime.now(UTC) - latest.observed_at).total_seconds())
    stale_after = timeframe_seconds(timeframe) * 3
    stale = age_seconds > stale_after

    # Creator validation records can be registered here when their provenance
    # is available. Until then, detections move the meter provisionally only.
    validated_pattern_registry: dict[str, dict[str, object]] = {}

    current_price = candles[-1].close
    true_ranges = []
    for index in range(max(1, len(candles) - 14), len(candles)):
        bar = candles[index]
        previous_close = candles[index - 1].close
        true_ranges.append(max(
            bar.high - bar.low,
            abs(bar.high - previous_close),
            abs(bar.low - previous_close),
        ))
    atr = sum(true_ranges) / len(true_ranges) if true_ranges else max(
        candles[-1].high - candles[-1].low, current_price * 0.001
    )
    proximity_radius = max(atr * 1.25, current_price * 0.001)
    pivot_zones: list[dict[str, object]] = []
    for zone in structure.zones:
        midpoint = (zone.lower + zone.upper) / 2.0
        distance = abs(current_price - midpoint)
        if distance > proximity_radius:
            continue
        if zone.kind == "SUPPORT":
            bias = "BULLISH" if current_price >= midpoint else "BEARISH"
        else:
            bias = "BEARISH" if current_price <= midpoint else "BULLISH"
        pivot_zones.append({
            "kind": zone.kind,
            "lower": zone.lower,
            "upper": zone.upper,
            "midpoint": midpoint,
            "bias": bias,
            "distance_fraction": distance / current_price,
            "weight": 0.75 * max(0.15, 1.0 - distance / proximity_radius),
        })

    pivot_source_candles = {
        frame: rows for frame, rows in candles_by_timeframe.items()
        if frame not in stale_timeframes
    }
    pivot_levels = build_style_pivot_levels(
        style=trading_style,
        candles_by_timeframe=pivot_source_candles,
        as_of=as_of,
    )
    for level in pivot_levels:
        price = float(level["price"])
        distance = abs(current_price - price)
        if distance <= proximity_radius * 2:
            kind = "SUPPORT" if price < current_price else "RESISTANCE"
            pivot_zones.append({
                "kind": kind,
                "family": level["family"], "level": level["level"],
                "period": level.get("period"),
                "source_timeframe": level.get("source_timeframe"),
                "lower": price, "upper": price, "midpoint": price,
                "bias": "BULLISH" if kind == "SUPPORT" else "BEARISH",
                "distance_fraction": distance / current_price,
                "weight": (0.65 if level.get("period", "").startswith("INTRADAY_") else 0.4)
                          * max(0.1, 1.0 - distance / (proximity_radius * 2)),
            })

    required_stale = any(
        frame in stale_timeframes
        for frame in {style_frames["bias"], style_frames["structure"],
                      style_frames["entry"], style_frames["pivot"]}
    )
    evidence_meter = build_evidence_meter(
        patterns, pivot_zones, stale=stale or required_stale,
        candle_count=len(candles), validation_registry=validated_pattern_registry,
    )
    pattern_signal = build_pattern_signal(
        patterns, validated_pattern_registry,
        stale=stale or required_stale, candle_count=len(candles),
    )
    market_context = calculate_market_context(candles, structure)
    bias_structure = structures_by_timeframe.get(style_frames["bias"])
    bias_direction = (
        bias_structure.breaks[-1].direction
        if bias_structure and bias_structure.breaks
        else bias_structure.regime if bias_structure else "UNKNOWN"
    )
    setup_structure = structures_by_timeframe.get(style_frames["structure"])
    setup_direction = (
        setup_structure.breaks[-1].direction
        if setup_structure and setup_structure.breaks
        else setup_structure.regime if setup_structure else "UNKNOWN"
    )
    pivot_score = build_pivot_confluence_score(
        current_price=current_price,
        entry_candles=candles,
        bias=bias_direction,
        pivot_levels=pivot_levels,
        patterns=patterns,
        structure_direction=setup_direction,
        pivot_timeframe=style_frames["pivot"],
    )
    trade_plan = build_style_trade_plan(
        style=trading_style, candles_by_timeframe=candles_by_timeframe,
        structures=structures_by_timeframe, patterns=patterns,
        pivot_levels=pivot_levels, stale_timeframes=stale_timeframes,
        validation_registry=validated_pattern_registry,
        validated_pattern_signal=pattern_signal.get("position") in {"BUY", "SELL"},
        pivot_confluence_score=float(pivot_score.get("score", 0)),
    )
    plan_attached = False
    for pattern in patterns:
        pattern["trade_plan"] = (
            trade_plan if not plan_attached and trade_plan.get("status") in {"CONDITIONAL", "PROVISIONAL"}
            and pattern.get("direction") == trade_plan.get("direction")
            and pattern.get("status") in {"CONFIRMED", "ACTIVE"} else None
        )
        if pattern["trade_plan"] is not None:
            plan_attached = True
        pattern["directional_evidence"] = (
            pattern.get("status") in {"CONFIRMED", "ACTIVE", "DEVELOPING"}
            and pattern.get("direction") in {"BULLISH", "BEARISH"}
        )

    bullish_count = int(evidence_meter["bullish_count"])
    bearish_count = int(evidence_meter["bearish_count"])
    meter_position = str(evidence_meter["position"])
    meter_reason = str(evidence_meter["reason"])

    return {
        "status": "STALE_DATA" if stale else "ANALYZED",
        "symbol": symbol,
        "timeframe": timeframe,
        "trading_style": trading_style,
        "timeframes": style_frames,
        "timeframe_status": {
            frame: {"available": len(archives.get(frame, [])) >= 20,
                    "candle_count": len(archives.get(frame, [])),
                    "stale": frame in stale_timeframes,
                    "error": archive_errors.get(frame)}
            for frame in requested_frames
        },
        "candle_count": len(candles),
        "provider": latest.provider,
        "feed": latest.feed,
        "last_closed_at": latest.candle.closed_at.isoformat(),
        "last_observed_at": latest.observed_at.isoformat(),
        "age_seconds": round(age_seconds, 2),
        "stale_after_seconds": stale_after,
        "mixed_sources": False,
        "directional_meter": {**evidence_meter, "position": meter_position, "bullish_count": bullish_count, "bearish_count": bearish_count, "reason": meter_reason},
        "pivot_zones": pivot_zones,
        "pivot_primary_timeframe": style_frames["pivot"],
        "pivot_levels": pivot_levels,
        "pivot_score": pivot_score,
        "market_context": market_context,
        "trade_plan": trade_plan,
        "pattern_signal": pattern_signal,
        "patterns": patterns,
        "market_structure": {
            "regime": structure.regime,
            "swings": len(structure.swings),
            "breaks": len(structure.breaks),
            "equal_levels": len(structure.equal_levels),
            "sweeps": len(structure.sweeps),
            "limitations": list(structure.limitations),
        },
        "reasons": (
            ["Archive data is stale; findings are historical context only."]
            if age_seconds > stale_after else []
        ),
    }
