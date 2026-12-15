from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from silent_pattern_ai.detectors import EvaluationContext
from silent_pattern_ai.live_scanner import LivePatternScanner
from silent_pattern_ai.models import Candle, PatternEvidence, SignalStatus
from silent_pattern_ai.registry import DetectorRegistry
from silent_pattern_ai.supabase_realtime import ArchiveDelivery, ArchiveDeliveryKind
def archived(minute: int):
    opened = datetime(2026, 12, 15, 20, minute, tzinfo=UTC)
    closed = datetime(2026, 12, 15, 20, minute + 5, tzinfo=UTC)
    candle = Candle(
        symbol="BTCUSD",
        timeframe="5m",
        opened_at=opened,
        closed_at=closed,
        open=100,
        high=105,
        low=99,
        close=103,
        volume=None,
        tick_volume=12,
        volume_source="TICK_COUNT",
    )
    return __import__("silent_pattern_ai.supabase_archive", fromlist=["ArchivedCandle"]).ArchivedCandle(
        candle=candle,
        provider="BiQuote",
        feed="BiQuote",
        observed_at=closed,
        close_evidence="PROVIDER_ISOPEN_FALSE",
        idempotency_key=f"BiQuote|BTCUSD|5m|{opened.isoformat()}",
    )


class ConfirmedDetector:
    detector_id = "test.confirmed"
    version = "1.0.0"

    def __init__(self, *, wrong_symbol=False, fail=False):
        self.calls = 0
        self.wrong_symbol = wrong_symbol
        self.fail = fail

    def detect(self, context: EvaluationContext):
        self.calls += 1
        if self.fail:
            raise RuntimeError("controlled detector failure")
        latest = context.candles[-1]
        return (
            PatternEvidence(
                pattern_name="Test Engulfing",
                detector_id=self.detector_id,
                detector_version=self.version,
                symbol="ETHUSD" if self.wrong_symbol else context.symbol,
                timeframe=context.timeframe,
                status=SignalStatus.CONFIRMED,
                observed_at=latest.closed_at,
                evidence=("Controlled test evidence.",),
            ),
        )


def registry_with(detector):
    registry = DetectorRegistry()
    registry.register(detector)
    return registry


def delivery(kind, *candles):
    return ArchiveDelivery(kind, "BTCUSD", "5m", tuple(candles))


def test_initial_snapshot_seeds_context_without_emitting_old_patterns():
    detector = ConfirmedDetector()
    scanner = LivePatternScanner(registry_with(detector))
    result = scanner.handle_delivery(
        delivery(ArchiveDeliveryKind.INITIAL_SNAPSHOT, archived(0), archived(5))
    )[0]

    assert result.status == "SEEDED"
    assert result.evidence == ()
    assert detector.calls == 0
    assert len(scanner.history("BTCUSD", "5m")) == 2


def test_incremental_closed_candle_runs_detectors_and_emits_only_new_evidence():
    detector = ConfirmedDetector()
    scanner = LivePatternScanner(registry_with(detector))
    scanner.handle_delivery(
        delivery(ArchiveDeliveryKind.INITIAL_SNAPSHOT, archived(0), archived(5))
    )

    result = scanner.handle_delivery(
        delivery(ArchiveDeliveryKind.INCREMENTAL, archived(10))
    )[0]

    assert result.status == "READY"
    assert len(result.evidence) == 1
    assert result.evidence[0].pattern_name == "Test Engulfing"
    assert result.evidence[0].status == SignalStatus.CONFIRMED
    assert result.as_of == archived(10).candle.closed_at
    assert detector.calls == 1


def test_duplicate_delivery_is_ignored_without_running_detectors_again():
    detector = ConfirmedDetector()
    scanner = LivePatternScanner(registry_with(detector))
    scanner.handle_delivery(delivery(ArchiveDeliveryKind.INITIAL_SNAPSHOT, archived(0)))
    item = archived(5)

    first = scanner.handle_delivery(delivery(ArchiveDeliveryKind.INCREMENTAL, item))[0]
    second = scanner.handle_delivery(delivery(ArchiveDeliveryKind.INCREMENTAL, item))[0]

    assert first.status == "READY"
    assert second.status == "DUPLICATE"
    assert second.evidence == ()
    assert detector.calls == 1


def test_rejects_unconfirmed_and_out_of_order_archive_candles():
    scanner = LivePatternScanner(registry_with(ConfirmedDetector()))
    scanner.handle_delivery(delivery(ArchiveDeliveryKind.INITIAL_SNAPSHOT, archived(5)))

    with pytest.raises(ValueError, match="explicit provider-confirmed"):
        scanner.handle_delivery(
            delivery(
                ArchiveDeliveryKind.INCREMENTAL,
                replace(archived(10), close_evidence="UNKNOWN"),
            )
        )

    with pytest.raises(ValueError, match="out of chronological order"):
        scanner.handle_delivery(
            delivery(ArchiveDeliveryKind.INCREMENTAL, archived(0))
        )


def test_detector_failures_and_invalid_evidence_are_reported_as_partial():
    failing = ConfirmedDetector(fail=True)
    scanner = LivePatternScanner(registry_with(failing))
    scanner.handle_delivery(delivery(ArchiveDeliveryKind.INITIAL_SNAPSHOT, archived(0)))
    failed_result = scanner.handle_delivery(
        delivery(ArchiveDeliveryKind.INCREMENTAL, archived(5))
    )[0]
    assert failed_result.status == "PARTIAL"
    assert failed_result.detector_issues[0].error_type == "RuntimeError"

    wrong = ConfirmedDetector(wrong_symbol=True)
    scanner = LivePatternScanner(registry_with(wrong))
    scanner.handle_delivery(delivery(ArchiveDeliveryKind.INITIAL_SNAPSHOT, archived(0)))
    invalid_result = scanner.handle_delivery(
        delivery(ArchiveDeliveryKind.INCREMENTAL, archived(5))
    )[0]
    assert invalid_result.status == "PARTIAL"
    assert invalid_result.evidence == ()
    assert invalid_result.detector_issues[0].error_type == "InvalidEvidence"


def test_provider_change_resets_history_instead_of_mixing_sources():
    detector = ConfirmedDetector()
    scanner = LivePatternScanner(registry_with(detector))
    scanner.handle_delivery(delivery(ArchiveDeliveryKind.INITIAL_SNAPSHOT, archived(0)))
    changed_source = replace(archived(5), provider="DifferentProvider")

    result = scanner.handle_delivery(
        delivery(ArchiveDeliveryKind.INCREMENTAL, changed_source)
    )[0]

    assert result.status == "WAIT"
    assert result.candle_count == 1
    assert result.evidence == ()
    assert detector.calls == 0
