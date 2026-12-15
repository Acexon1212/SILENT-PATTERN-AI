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
from silent_pattern_ai.pattern_signal import build_evidence_meter
from silent_pattern_ai.supabase_archive import SupabaseArchiveError, SupabaseArchiveReader
from silent_pattern_ai.trade_planning import (
    STYLE_TIMEFRAMES,
    build_style_trade_plan,
    calculate_market_context,
    calculate_pivot_families,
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
    as_of: datetime | None = None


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


def resolve_scan_timeframe(requested: str, *, replay: bool, style_frames: dict[str, str]) -> str:
    timeframe = requested.strip().lower() if replay else style_frames["entry"]
    if timeframe not in {"1m", "5m", "15m", "30m", "1h", "4h", "1d"}:
        raise HTTPException(status_code=422, detail="Unsupported timeframe.")
    timeframe_seconds(timeframe)
    return timeframe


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
    # Normal live scans use the preset's execution timeframe. Historical replay
    # must instead analyze the exact chart timeframe being stepped through.
    timeframe = resolve_scan_timeframe(
        payload.timeframe, replay=payload.as_of is not None, style_frames=style_frames
    )
    requested_frames = sorted(set(style_frames.values()) | {"1d", timeframe})
    archives = {}
    archive_errors = {}
    for frame in requested_frames:
        try:
            archives[frame] = reader.fetch_closed_candles(symbol, frame, limit=payload.limit)
        except ValueError as exc:
            archive_errors[frame] = str(exc)
        except SupabaseArchiveError:
            archive_errors[frame] = "Could not read this timeframe from the authenticated CORE archive."
    if payload.as_of is not None:
        cutoff = payload.as_of
        if cutoff.tzinfo is None:
            cutoff = cutoff.replace(tzinfo=UTC)
        archives = {
            frame: [row for row in rows if row.candle.closed_at <= cutoff]
            for frame, rows in archives.items()
        }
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
    # Scan every available preset timeframe independently. Higher-timeframe
    # detections are confirmation context; they are not silently merged into
    # execution-timeframe trade triggers.
    timeframe_patterns: dict[str, list[dict[str, object]]] = {}
    for frame, frame_candles in candles_by_timeframe.items():
        if len(frame_candles) < 20:
            timeframe_patterns[frame] = []
            continue
        frame_context = EvaluationContext(
            symbol, frame, frame_candles[-1].closed_at, frame_candles
        )
        frame_hits = []
        for evidence in CandlestickPatternDetector().detect(frame_context):
            frame_hits.append({
                "type": "CANDLESTICK",
                "name": evidence.pattern_name,
                "direction": "BULLISH" if evidence.pattern_name.startswith("Bullish") else "BEARISH",
                "status": evidence.status.value,
                "confirmed_at": evidence.observed_at.isoformat(),
                "detector_id": evidence.detector_id,
            })
        for gap in detect_fair_value_gaps(frame_candles, as_of=frame_candles[-1].closed_at):
            frame_hits.append({
                "type": "FAIR_VALUE_GAP",
                "name": gap.direction.replace("_", " ") + " FVG",
                "direction": gap.direction,
                "status": gap.status,
                "confirmed_at": gap.confirmed_at.isoformat(),
                "detector_id": "native.institutional.fvg",
            })
        for block in detect_order_blocks(frame_candles, as_of=frame_candles[-1].closed_at):
            frame_hits.append({
                "type": "ORDER_BLOCK",
                "name": block.direction.replace("_", " ") + " Order Block",
                "direction": block.direction,
                "status": block.status,
                "confirmed_at": block.confirmed_at.isoformat(),
                "detector_id": "native.institutional.order-block",
            })
        frame_structure = structures_by_timeframe.get(frame)
        if frame_structure is not None:
            for event in frame_structure.breaks:
                frame_hits.append({
                    "type": "STRUCTURE_BREAK",
                    "name": event.kind,
                    "direction": event.direction,
                    "status": "CONFIRMED",
                    "confirmed_at": event.occurred_at.isoformat(),
                    "detector_id": "native.market-structure",
                })
            for harmonic in detect_harmonic_patterns(
                frame_structure.swings, as_of=frame_candles[-1].closed_at
            ):
                frame_hits.append({
                    "type": "HARMONIC",
                    "name": harmonic.name,
                    "direction": harmonic.direction,
                    "status": "CONFIRMED",
                    "confirmed_at": harmonic.confirmed_at.isoformat(),
                    "detector_id": "native.harmonic." + harmonic.name.lower(),
                })
        timeframe_patterns[frame] = frame_hits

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

    daily_rows = archives.get("1d", [])
    pivot_levels = calculate_pivot_families(daily_rows[-1].candle) if daily_rows else []
    for level in pivot_levels:
        price = float(level["price"])
        distance = abs(current_price - price)
        if distance <= proximity_radius * 2:
            is_support = str(level["level"]).startswith("S")
            pivot_zones.append({
                "kind": "SUPPORT" if is_support else "RESISTANCE",
                "family": level["family"], "level": level["level"],
                "lower": price, "upper": price, "midpoint": price,
                "bias": ("BULLISH" if current_price >= price else "BEARISH")
                        if is_support else
                        ("BEARISH" if current_price <= price else "BULLISH"),
                "distance_fraction": distance / current_price,
                "weight": 0.55 * max(0.1, 1.0 - distance / (proximity_radius * 2)),
            })

    evidence_meter = build_evidence_meter(
        patterns, pivot_zones, stale=stale or bool(stale_timeframes),
        candle_count=len(candles), validation_registry=validated_pattern_registry,
    )
    pattern_signal = evidence_meter
    market_context = calculate_market_context(candles, structure)
    trade_plan = build_style_trade_plan(
        style=trading_style, candles_by_timeframe=candles_by_timeframe,
        structures=structures_by_timeframe, patterns=patterns,
        pivot_levels=pivot_levels, stale_timeframes=stale_timeframes,
    )
    plan_attached = False
    for pattern in patterns:
        pattern["trade_plan"] = (
            trade_plan if not plan_attached and trade_plan.get("status") == "CONDITIONAL"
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
            frame: {
                "available": len(archives.get(frame, [])) >= 20,
                "candle_count": len(archives.get(frame, [])),
                "stale": frame in stale_timeframes,
                "error": archive_errors.get(frame),
                "regime": (
                    structures_by_timeframe[frame].regime
                    if frame in structures_by_timeframe else "UNKNOWN"
                ),
                "direction": (
                    structures_by_timeframe[frame].breaks[-1].direction
                    if frame in structures_by_timeframe and structures_by_timeframe[frame].breaks
                    else (
                        structures_by_timeframe[frame].regime
                        if frame in structures_by_timeframe
                        and structures_by_timeframe[frame].regime in {"BULLISH", "BEARISH"}
                        else "UNKNOWN"
                    )
                ),
                "pattern_count": len(timeframe_patterns.get(frame, [])),
            }
            for frame in requested_frames
        },
        "timeframe_patterns": timeframe_patterns,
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
        "pivot_levels": pivot_levels,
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
