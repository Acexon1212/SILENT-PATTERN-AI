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
from silent_pattern_ai.supabase_archive import SupabaseArchiveReader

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
    timeframe = payload.timeframe.strip().lower()
    try:
        archived = reader.fetch_closed_candles(symbol, timeframe, limit=payload.limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Could not read the authenticated SILENT CORE archive.") from exc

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

    # Geometry uses confirmed closed-candle swings only; it is conditional
    # until a separate multi-timeframe alignment check confirms the setup.
    confirmed_highs = sorted({point.price for point in structure.swings if point.kind == "HIGH" and point.confirmed_at <= as_of})
    confirmed_lows = sorted({point.price for point in structure.swings if point.kind == "LOW" and point.confirmed_at <= as_of})
    last_price = candles[-1].close
    for pattern in patterns:
        direction = pattern.get("direction")
        plan = None
        if not stale and direction in {"BULLISH", "BEARISH"}:
            if direction == "BULLISH":
                stops = [price for price in confirmed_lows if price < last_price]
                targets = sorted(price for price in confirmed_highs if price > last_price)
                stop = max(stops) if stops else None
            else:
                stops = [price for price in confirmed_highs if price > last_price]
                targets = sorted((price for price in confirmed_lows if price < last_price), reverse=True)
                stop = min(stops) if stops else None
            if stop is not None and len(targets) >= 2:
                risk = abs(last_price - stop)
                reward_one = abs(targets[0] - last_price)
                reward_two = abs(targets[1] - last_price)
                if risk > 0 and reward_one > 0 and reward_two > reward_one:
                    plan = {
                        "status": "CONDITIONAL",
                        "direction": "LONG" if direction == "BULLISH" else "SHORT",
                        "entry": last_price, "tp1": targets[0], "tp2": targets[1], "sl": stop,
                        "risk_reward_1": round(reward_one / risk, 3),
                        "risk_reward_2": round(reward_two / risk, 3),
                        "entry_source": "latest provider-confirmed closed candle",
                        "stop_source": "nearest confirmed opposing swing",
                        "target_source": "next two confirmed structure swings",
                        "limitations": ["Single-timeframe geometry only; wait for CORE multi-timeframe alignment and fresh quote confirmation."],
                    }
        pattern["trade_plan"] = plan
        if direction in {"BULLISH", "BEARISH"} and pattern.get("status") in {"CONFIRMED", "ACTIVE", "DEVELOPING"}:
            pattern["directional_evidence"] = True

    bullish_count = sum(1 for item in patterns if item.get("direction") == "BULLISH" and item.get("directional_evidence"))
    bearish_count = sum(1 for item in patterns if item.get("direction") == "BEARISH" and item.get("directional_evidence"))
    if stale or len(candles) < 100 or (bullish_count and bearish_count):
        meter_position = "WAIT / UNASSESSED"
        meter_reason = "Stale, insufficient or conflicting pattern evidence."
    elif bullish_count == 0 and bearish_count == 0:
        meter_position = "NEUTRAL"
        meter_reason = "Fresh archive; no directional detector evidence is currently dominant."
    elif bullish_count >= 3:
        meter_position = "STRONG BUY"
        meter_reason = "At least three bullish detector findings; single-timeframe research evidence only."
    elif bullish_count:
        meter_position = "BUY"
        meter_reason = "Bullish detector findings; single-timeframe research evidence only."
    elif bearish_count >= 3:
        meter_position = "STRONG SELL"
        meter_reason = "At least three bearish detector findings; single-timeframe research evidence only."
    else:
        meter_position = "SELL"
        meter_reason = "Bearish detector findings; single-timeframe research evidence only."

    return {
        "status": "STALE_DATA" if stale else "ANALYZED",
        "symbol": symbol,
        "timeframe": timeframe,
        "candle_count": len(candles),
        "provider": latest.provider,
        "feed": latest.feed,
        "last_closed_at": latest.candle.closed_at.isoformat(),
        "last_observed_at": latest.observed_at.isoformat(),
        "age_seconds": round(age_seconds, 2),
        "stale_after_seconds": stale_after,
        "mixed_sources": False,
        "directional_meter": {"position": meter_position, "bullish_count": bullish_count, "bearish_count": bearish_count, "reason": meter_reason},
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
