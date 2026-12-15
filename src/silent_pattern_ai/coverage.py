"""Explicit provenance, gap, freshness and session-coverage assessment.

No exchange calendar or expected candle cadence is inferred. The caller supplies
provider identity, expected interval, freshness limit and optional session windows.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .models import Candle


@dataclass(frozen=True, slots=True)
class CandleSource:
    provider: str
    feed: str | None = None
    retrieved_at: datetime | None = None
    calendar_id: str | None = None


@dataclass(frozen=True, slots=True)
class CoverageReport:
    provider: str
    feed: str | None
    calendar_id: str | None
    status: str
    latest_closed_at: datetime | None
    age_seconds: float | None
    freshness: str
    candle_count: int
    gap_count: int
    session_alignment: str
    missing_windows: int
    limitations: tuple[str, ...]


def assess_series_coverage(
    candles: Sequence[Candle],
    *,
    source: CandleSource,
    as_of: datetime,
    expected_interval: timedelta,
    maximum_age: timedelta,
    expected_sessions: Sequence[tuple[datetime, datetime]] | None = None,
) -> CoverageReport:
    """Assess one chronological closed-candle series against caller-supplied rules."""
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")
    if not source.provider.strip():
        raise ValueError("provider must be non-empty")
    if source.retrieved_at is not None and (
        source.retrieved_at.tzinfo is None or source.retrieved_at.utcoffset() is None
    ):
        raise ValueError("retrieved_at must be timezone-aware")
    if expected_interval <= timedelta(0) or maximum_age <= timedelta(0):
        raise ValueError("expected_interval and maximum_age must be positive")
    if not candles:
        return CoverageReport(
            source.provider, source.feed, source.calendar_id, "MISSING",
            None, None, "UNAVAILABLE", 0, 0,
            "UNASSESSED" if expected_sessions is None else "MISSING",
            len(expected_sessions or ()), ("No candles supplied.",),
        )

    previous: Candle | None = None
    gaps = 0
    invalid: list[str] = []
    for index, candle in enumerate(candles):
        if not candle.is_timezone_aware:
            invalid.append(f"candle[{index}] has naive timestamps")
            continue
        if candle.closed_at > as_of:
            invalid.append(f"candle[{index}] is not closed by as_of")
        if candle.closed_at - candle.opened_at != expected_interval:
            invalid.append(f"candle[{index}] duration differs from expected interval")
        if previous is not None:
            if candle.symbol != previous.symbol or candle.timeframe != previous.timeframe:
                invalid.append("mixed symbol or timeframe")
            if candle.opened_at < previous.closed_at:
                invalid.append("overlapping or duplicate candles")
            elif candle.opened_at > previous.closed_at:
                gaps += 1
        previous = candle

    latest = candles[-1].closed_at
    age = (as_of.astimezone(timezone.utc) - latest.astimezone(timezone.utc)).total_seconds()
    if age < 0:
        invalid.append("latest candle closes after as_of")
    freshness = "FRESH" if 0 <= age <= maximum_age.total_seconds() else "STALE"

    alignment = "UNASSESSED"
    missing = 0
    if expected_sessions is not None:
        windows = []
        for start, end in expected_sessions:
            if (start.tzinfo is None or start.utcoffset() is None
                    or end.tzinfo is None or end.utcoffset() is None):
                raise ValueError("expected session boundaries must be timezone-aware")
            if start >= end:
                raise ValueError("expected session windows must have positive duration")
            windows.append((start.astimezone(timezone.utc), end.astimezone(timezone.utc)))
        observed = {
            (c.opened_at.astimezone(timezone.utc), c.closed_at.astimezone(timezone.utc))
            for c in candles if c.is_timezone_aware
        }
        missing = sum((start, end) not in observed for start, end in windows)
        straddles = any(
            not any(start <= c.opened_at.astimezone(timezone.utc)
                    and c.closed_at.astimezone(timezone.utc) <= end
                    for start, end in windows)
            for c in candles if c.is_timezone_aware
        )
        alignment = "ALIGNED" if missing == 0 and not straddles else "MISALIGNED"

    if invalid:
        status = "INVALID"
    elif freshness == "STALE":
        status = "STALE"
    elif gaps or alignment == "MISALIGNED":
        status = "INCOMPLETE"
    else:
        status = "READY"
    limitations = [
        "Provider identity is caller-supplied and is not independently authenticated here.",
        "Freshness uses the caller-supplied maximum_age; no universal threshold is assumed.",
        "Session alignment is assessed only against caller-supplied session windows.",
    ]
    if source.retrieved_at is not None and source.retrieved_at > as_of:
        limitations.append("Retrieval timestamp is later than as_of.")
        status = "INVALID"
    return CoverageReport(
        source.provider, source.feed, source.calendar_id, status, latest,
        round(age, 3), freshness, len(candles), gaps, alignment, missing,
        tuple(limitations),
    )
