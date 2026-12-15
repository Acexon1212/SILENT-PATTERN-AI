"""Causal multi-timeframe structure alignment; never a trade signal."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from .coverage import CoverageReport
from .directional_meter import DirectionalMeter, build_directional_meter
from .market_structure import analyze_market_structure
from .models import Candle, PatternEvidence, SignalStatus

DEFAULT_TIMEFRAMES = ("1d", "4h", "1h", "15m", "5m")


@dataclass(frozen=True, slots=True)
class TimeframeEvidence:
    timeframe: str
    status: str
    bias: str
    latest_closed_at: datetime | None
    candle_count: int
    structure_regime: str | None
    last_break_direction: str | None
    limitations: tuple[str, ...] = ()
    provider: str | None = None
    coverage_status: str = "UNASSESSED"
    gap_count: int = 0
    freshness: str = "UNASSESSED"
    age_seconds: float | None = None
    session_alignment: str = "UNASSESSED"
    confirmed_patterns: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MultiTimeframeAnalysis:
    symbol: str
    as_of: datetime
    timeframes: tuple[TimeframeEvidence, ...]
    higher_timeframe_bias: str
    overall_bias: str
    alignment_count: int
    required_count: int
    status: str
    directional_meter: DirectionalMeter
    limitations: tuple[str, ...]


def analyze_multi_timeframe(
    candles_by_timeframe: Mapping[str, Sequence[Candle]],
    *,
    as_of: datetime,
    required_timeframes: tuple[str, ...] = DEFAULT_TIMEFRAMES,
    minimum_bars: int = 5,
    left_bars: int = 2,
    right_bars: int = 2,
    coverage_by_timeframe: Mapping[str, CoverageReport] | None = None,
    pattern_evidence_by_timeframe: Mapping[str, Sequence[PatternEvidence]] | None = None,
    bias_timeframes: tuple[str, ...] | None = None,
) -> MultiTimeframeAnalysis:
    """Compare closed-bar structure across caller-selected timeframes.

    The caller supplies each timeframe independently. Each series is analyzed
    only through candles closed by as_of. Missing or short series remain
    unavailable; neutral or conflicting evidence never becomes forced alignment.
    This function does not create entries, stops, targets, or trade signals.
    """
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    if not required_timeframes or minimum_bars < 3:
        raise ValueError("required timeframes must be non-empty and minimum_bars at least 3")
    normalized_required = tuple(item.strip().lower() for item in required_timeframes)
    if any(not item for item in normalized_required) or len(set(normalized_required)) != len(normalized_required):
        raise ValueError("required timeframes must be unique and non-empty")

    normalized_data: dict[str, Sequence[Candle]] = {}
    for key, series in candles_by_timeframe.items():
        normalized = key.strip().lower()
        if not normalized:
            raise ValueError("timeframe keys must be non-empty")
        if normalized in normalized_data:
            raise ValueError("duplicate timeframe keys after normalization")
        normalized_data[normalized] = series

    available_symbols = {
        candle.symbol
        for timeframe in normalized_required
        for candle in normalized_data.get(timeframe, ())
    }
    if len(available_symbols) > 1:
        raise ValueError("all timeframes must belong to the same symbol")
    if not available_symbols:
        raise ValueError("at least one required timeframe must contain candles")
    symbol = next(iter(available_symbols))

    normalized_coverage = {key.strip().lower(): value for key, value in (coverage_by_timeframe or {}).items()}
    normalized_patterns = {key.strip().lower(): value for key, value in (pattern_evidence_by_timeframe or {}).items()}
    evidence: list[TimeframeEvidence] = []
    for timeframe in normalized_required:
        candles = normalized_data.get(timeframe)
        if not candles:
            evidence.append(TimeframeEvidence(
                timeframe, "MISSING", "UNAVAILABLE", None, 0, None, None,
                ("No candle history supplied for this timeframe.",),
                provider=normalized_coverage.get(timeframe).provider if timeframe in normalized_coverage else None,
                coverage_status=normalized_coverage.get(timeframe).status if timeframe in normalized_coverage else "MISSING",
            ))
            continue
        if any(candle.timeframe.strip().lower() != timeframe for candle in candles):
            raise ValueError("candle timeframe does not match its series key")
        if any(candle.symbol != symbol for candle in candles):
            raise ValueError("all timeframes must belong to the same symbol")
        latest = candles[-1].closed_at
        result = analyze_market_structure(
            candles, as_of=as_of, left_bars=left_bars, right_bars=right_bars
        )
        coverage = normalized_coverage.get(timeframe)
        if coverage is not None and coverage.status != "READY":
            evidence.append(TimeframeEvidence(
                timeframe, coverage.status, "UNAVAILABLE", latest, len(candles),
                result.regime, None, coverage.limitations,
                provider=coverage.provider, coverage_status=coverage.status,
                gap_count=coverage.gap_count, freshness=coverage.freshness,
                age_seconds=coverage.age_seconds,
                session_alignment=coverage.session_alignment,
            ))
            continue
        if len(candles) < minimum_bars:
            evidence.append(TimeframeEvidence(
                timeframe, "INSUFFICIENT_HISTORY", "UNAVAILABLE", latest,
                len(candles), result.regime, None,
                (f"Requires at least {minimum_bars} closed candles.",),
            ))
            continue
        bias = result.regime if result.regime in ("BULLISH", "BEARISH") else "NEUTRAL"
        last_break = result.breaks[-1].direction if result.breaks else None
        patterns = normalized_patterns.get(timeframe, ())
        confirmed = tuple(dict.fromkeys(
            item.pattern_name for item in patterns
            if item.status == SignalStatus.CONFIRMED
            and item.symbol == symbol
            and item.timeframe.strip().lower() == timeframe
            and item.observed_at.tzinfo is not None
            and item.observed_at.utcoffset() is not None
            and item.observed_at <= as_of
        ))
        evidence.append(TimeframeEvidence(
            timeframe, "READY", bias, latest, len(candles), result.regime,
            last_break, result.limitations,
            provider=coverage.provider if coverage else None,
            coverage_status=coverage.status if coverage else "UNASSESSED",
            gap_count=coverage.gap_count if coverage else 0,
            freshness=coverage.freshness if coverage else "UNASSESSED",
            age_seconds=coverage.age_seconds if coverage else None,
            session_alignment=coverage.session_alignment if coverage else "UNASSESSED",
            confirmed_patterns=confirmed,
        ))

    meter = build_directional_meter(
        tuple((item.timeframe, item.status, item.bias) for item in evidence)
    )
    by_timeframe = {item.timeframe: item for item in evidence}
    normalized_bias = tuple(
        item.strip().lower()
        for item in (("1d", "4h", "1h") if bias_timeframes is None else bias_timeframes)
    )
    if not normalized_bias or any(item not in normalized_required for item in normalized_bias):
        raise ValueError("bias timeframes must be a non-empty subset of required timeframes")
    higher = [by_timeframe[key] for key in normalized_bias]
    if any(item.status != "READY" for item in higher):
        higher_bias = "UNAVAILABLE"
    else:
        higher_directions = {item.bias for item in higher}
        higher_bias = next(iter(higher_directions)) if len(higher_directions) == 1 else "MIXED"

    if any(item.status != "READY" for item in evidence):
        overall = "UNAVAILABLE"
        alignment = 0
        status = "WAIT"
    else:
        directions = {item.bias for item in evidence}
        if directions == {"BULLISH"} or directions == {"BEARISH"}:
            overall = next(iter(directions))
            alignment = len(evidence)
            status = "ALIGNED"
        elif directions == {"NEUTRAL"}:
            overall = "NEUTRAL"
            alignment = 0
            status = "WAIT"
        else:
            overall = "MIXED"
            alignment = 0
            status = "WAIT"

    return MultiTimeframeAnalysis(
        symbol, as_of, tuple(evidence), higher_bias, overall, alignment,
        len(normalized_required), status, meter,
        (
            "Only candles closed by as_of are considered.",
            "Timeframe series are analyzed independently; no forming higher-timeframe candle is promoted.",
            "NEUTRAL, MIXED, missing or short-history evidence produces WAIT.",
            "The five-state meter is a weighted evidence gauge, not a probability or prediction.",
            "Missing frames reduce meter coverage; a directional reading does not override WAIT.",
            "Provider provenance, gap counts, freshness and session alignment are included only when caller-supplied coverage reports are provided.",
            "Confirmed institutional/harmonic labels are displayed separately and do not add duplicate directional votes.",
            "This is structural confluence evidence, not an entry or trade recommendation.",
        ),
    )
