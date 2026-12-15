"""Confirmed-candle live scanner built on the SILENT CORE archive delivery contract.

Initial archive snapshots seed context only. Only later incremental deliveries
run detectors, preventing old patterns from being presented as fresh live signals.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from datetime import datetime

from .detectors import EvaluationContext
from .models import PatternEvidence, SignalStatus
from .registry import DetectorRegistry
from .supabase_archive import ArchivedCandle
from .supabase_realtime import ArchiveDelivery, ArchiveDeliveryKind


@dataclass(frozen=True, slots=True)
class DetectorIssue:
    detector_id: str
    error_type: str
    message: str


@dataclass(frozen=True, slots=True)
class LiveScanResult:
    status: str
    symbol: str
    timeframe: str
    as_of: datetime | None
    last_closed_at: datetime | None
    candle_count: int
    provider: str | None
    feed: str | None
    evidence: tuple[PatternEvidence, ...] = ()
    detector_issues: tuple[DetectorIssue, ...] = ()
    reasons: tuple[str, ...] = ()


class LivePatternScanner:
    """Maintain one causal candle history per symbol/timeframe and emit new evidence."""

    def __init__(self, registry: DetectorRegistry, *, max_history: int = 500) -> None:
        if isinstance(max_history, bool) or not isinstance(max_history, int) or max_history < 3:
            raise ValueError("max_history must be an integer of at least three")
        self.registry = registry
        self.max_history = max_history
        self._history: dict[tuple[str, str], deque[ArchivedCandle]] = {}
        self._source: dict[tuple[str, str], tuple[str, str]] = {}
        self._seen_keys: dict[tuple[str, str], set[str]] = {}
        self._seen_order: dict[tuple[str, str], deque[str]] = {}
        self._emitted: dict[tuple[str, str], set[tuple[str, str, str, datetime]]] = {}
        self._last_evaluation: dict[tuple[str, str], datetime] = {}
        self._seen_limit = max_history * 4

    def handle_delivery(self, delivery: ArchiveDelivery) -> tuple[LiveScanResult, ...]:
        """Seed on initial snapshot; evaluate detectors only for incremental candles."""
        symbol = delivery.symbol.strip().upper()
        timeframe = delivery.timeframe.strip().lower()
        if not symbol or not timeframe:
            raise ValueError("archive delivery must identify a symbol and timeframe")
        if delivery.kind == ArchiveDeliveryKind.INITIAL_SNAPSHOT:
            return (self._seed(delivery, symbol, timeframe),)
        if delivery.kind != ArchiveDeliveryKind.INCREMENTAL:
            raise ValueError(f"unsupported archive delivery kind: {delivery.kind}")

        results = []
        for item in delivery.candles:
            results.append(self._process(item, symbol, timeframe))
        return tuple(results)

    def history(self, symbol: str, timeframe: str) -> tuple[ArchivedCandle, ...]:
        """Return the current bounded, chronological closed-candle context."""
        key = (symbol.strip().upper(), timeframe.strip().lower())
        return tuple(self._history.get(key, ()))

    def _seed(
        self, delivery: ArchiveDelivery, symbol: str, timeframe: str
    ) -> LiveScanResult:
        key = (symbol, timeframe)
        self._reset(key)
        ordered = sorted(
            delivery.candles,
            key=lambda item: (item.candle.opened_at, item.idempotency_key),
        )
        sources = {(item.provider, item.feed) for item in ordered}
        if len(sources) > 1:
            raise ValueError("initial snapshot mixes provider/feed sources")
        for item in ordered:
            self._validate_archive_item(item, symbol, timeframe)
            self._append(item, key)

        history = self._history.get(key, ())
        latest = history[-1] if history else None
        if latest:
            self._last_evaluation[key] = latest.candle.closed_at
        source = self._source.get(key)
        reasons = (
            "Initial archive history was loaded as context only.",
            "No detectors ran against warm-start history; only later incremental candles can emit new evidence.",
        )
        if not history:
            reasons += ("The initial archive contained no candles; waiting for the first closed candle.",)
        return LiveScanResult(
            "SEEDED",
            symbol,
            timeframe,
            latest.candle.closed_at if latest else None,
            latest.candle.closed_at if latest else None,
            len(history),
            source[0] if source else None,
            source[1] if source else None,
            reasons=reasons,
        )

    def _process(
        self, item: ArchivedCandle, symbol: str, timeframe: str
    ) -> LiveScanResult:
        self._validate_archive_item(item, symbol, timeframe)
        key = (symbol, timeframe)
        source_changed = self._source.get(key) not in (None, (item.provider, item.feed))
        if source_changed:
            self._reset(key)

        if not self._append(item, key):
            history = self._history[key]
            source = self._source[key]
            return LiveScanResult(
                "DUPLICATE",
                symbol,
                timeframe,
                item.candle.closed_at,
                history[-1].candle.closed_at,
                len(history),
                source[0],
                source[1],
                reasons=("Duplicate idempotency key or identical candle was ignored.",),
            )

        history = self._history[key]
        source = self._source[key]
        previous_as_of = self._last_evaluation.get(key)
        current = item.candle
        if source_changed:
            self._last_evaluation[key] = current.closed_at
            return LiveScanResult(
                "WAIT",
                symbol,
                timeframe,
                current.closed_at,
                current.closed_at,
                len(history),
                source[0],
                source[1],
                reasons=("Provider/feed changed; prior history was reset to prevent mixing sources.",),
            )

        detector_ids = self.registry.list_ids()
        if not detector_ids:
            self._last_evaluation[key] = current.closed_at
            return LiveScanResult(
                "WAIT",
                symbol,
                timeframe,
                current.closed_at,
                current.closed_at,
                len(history),
                source[0],
                source[1],
                reasons=("No detectors are registered.",),
            )

        context = EvaluationContext(
            symbol=symbol,
            timeframe=timeframe,
            as_of=current.closed_at,
            candles=tuple(archived.candle for archived in history),
        )
        evidence: list[PatternEvidence] = []
        issues: list[DetectorIssue] = []
        emitted = self._emitted.setdefault(key, set())

        for detector_id in detector_ids:
            detector = self.registry.get(detector_id)
            try:
                found = tuple(detector.detect(context))
            except Exception as exc:  # noqa: BLE001 - isolate individual detector failures
                issues.append(DetectorIssue(detector_id, type(exc).__name__, str(exc)[:240]))
                continue

            for pattern in found:
                if not isinstance(pattern, PatternEvidence):
                    issues.append(
                        DetectorIssue(detector_id, "InvalidEvidence", "Detector returned a non-evidence item.")
                    )
                    continue
                issue = self._validate_evidence(pattern, detector_id, detector.version, context)
                if issue is not None:
                    issues.append(issue)
                    continue
                if previous_as_of is not None and pattern.observed_at <= previous_as_of:
                    continue
                evidence_key = (
                    pattern.detector_id,
                    pattern.detector_version,
                    pattern.pattern_name,
                    pattern.observed_at,
                )
                if evidence_key in emitted:
                    continue
                emitted.add(evidence_key)
                evidence.append(pattern)

        self._last_evaluation[key] = current.closed_at
        return LiveScanResult(
            "PARTIAL" if issues else "READY",
            symbol,
            timeframe,
            current.closed_at,
            current.closed_at,
            len(history),
            source[0],
            source[1],
            tuple(evidence),
            tuple(issues),
            (
                "Only provider-confirmed closed candles are evaluated.",
                "Evidence is descriptive; no probability, profitability or execution claim is made.",
                "No ranking score is assigned until independently validated ranking rules exist.",
            ),
        )

    def _append(self, item: ArchivedCandle, key: tuple[str, str]) -> bool:
        candle = item.candle
        if item.idempotency_key in self._seen_keys.setdefault(key, set()):
            return False
        history = self._history.setdefault(key, deque(maxlen=self.max_history))
        if history:
            previous = history[-1].candle
            if candle.opened_at < previous.opened_at:
                raise ValueError("incremental candle arrived out of chronological order")
            if candle.opened_at == previous.opened_at:
                if self._same_bar(candle, previous):
                    self._remember_key(key, item.idempotency_key)
                    return False
                raise ValueError("conflicting candles share the same series open timestamp")
            if candle.opened_at < previous.closed_at:
                raise ValueError("incremental candle overlaps the previous candle")

        source = (item.provider, item.feed)
        self._source[key] = source
        history.append(item)
        self._remember_key(key, item.idempotency_key)
        return True

    def _remember_key(self, key: tuple[str, str], idempotency_key: str) -> None:
        seen = self._seen_keys.setdefault(key, set())
        order = self._seen_order.setdefault(key, deque())
        if idempotency_key in seen:
            return
        if len(order) >= self._seen_limit:
            seen.discard(order.popleft())
        order.append(idempotency_key)
        seen.add(idempotency_key)

    def _reset(self, key: tuple[str, str]) -> None:
        self._history.pop(key, None)
        self._source.pop(key, None)
        self._seen_keys.pop(key, None)
        self._seen_order.pop(key, None)
        self._emitted.pop(key, None)
        self._last_evaluation.pop(key, None)

    @staticmethod
    def _same_bar(left, right) -> bool:
        return (
            left.opened_at == right.opened_at
            and left.closed_at == right.closed_at
            and left.open == right.open
            and left.high == right.high
            and left.low == right.low
            and left.close == right.close
            and left.volume == right.volume
            and left.tick_volume == right.tick_volume
            and left.volume_source == right.volume_source
        )

    @staticmethod
    def _validate_archive_item(
        item: ArchivedCandle, symbol: str, timeframe: str
    ) -> None:
        candle = item.candle
        if item.close_evidence != "PROVIDER_ISOPEN_FALSE":
            raise ValueError("scanner accepts only explicit provider-confirmed closed candles")
        if not item.provider.strip() or not item.feed.strip() or not item.idempotency_key.strip():
            raise ValueError("provider, feed and idempotency provenance are required")
        if candle.symbol != symbol or candle.timeframe.strip().lower() != timeframe:
            raise ValueError("archive candle does not match delivery series")
        if not candle.is_timezone_aware:
            raise ValueError("candle timestamps must be timezone-aware")
        if (
            item.observed_at.tzinfo is None
            or item.observed_at.utcoffset() is None
            or item.observed_at < candle.closed_at
        ):
            raise ValueError("archive observed_at must be timezone-aware and no earlier than candle close")
        if candle.opened_at >= candle.closed_at:
            raise ValueError("candle open must precede close")
        values = (candle.open, candle.high, candle.low, candle.close)
        if any(not math.isfinite(value) or value <= 0 for value in values):
            raise ValueError("OHLC values must be finite and positive")
        if candle.low > min(candle.open, candle.close) or candle.high < max(
            candle.open, candle.close
        ) or candle.low > candle.high:
            raise ValueError("candle has inconsistent OHLC geometry")
        for label, value in (("volume", candle.volume), ("tick volume", candle.tick_volume)):
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError(f"{label} must be finite and nonnegative")

    @staticmethod
    def _validate_evidence(
        pattern: PatternEvidence,
        detector_id: str,
        detector_version: str,
        context: EvaluationContext,
    ) -> DetectorIssue | None:
        if pattern.detector_id != detector_id or pattern.detector_version != detector_version:
            return DetectorIssue(detector_id, "InvalidEvidence", "Detector identity/version mismatch.")
        if pattern.symbol != context.symbol or pattern.timeframe != context.timeframe:
            return DetectorIssue(detector_id, "InvalidEvidence", "Evidence belongs to another series.")
        if (
            pattern.observed_at.tzinfo is None
            or pattern.observed_at.utcoffset() is None
            or pattern.observed_at > context.as_of
        ):
            return DetectorIssue(detector_id, "InvalidEvidence", "Evidence timestamp is naive or in the future.")
        if pattern.status not in (SignalStatus.CONFIRMED, SignalStatus.DEVELOPING):
            return DetectorIssue(detector_id, "InvalidEvidence", "Evidence status is not publishable.")
        return None
