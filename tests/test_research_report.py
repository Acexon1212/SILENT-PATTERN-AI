from datetime import datetime, timezone
import json

import pytest

from silent_pattern_ai.live_scanner import DetectorIssue, LiveScanResult
from silent_pattern_ai.models import PatternEvidence, PriceLevels, SignalStatus
from silent_pattern_ai.research_report import build_research_report


NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


def result(*, status="READY", evidence=(), issues=(), reasons=()):
    return LiveScanResult(
        status=status,
        symbol="BTCUSDT",
        timeframe="5m",
        as_of=NOW,
        last_closed_at=NOW,
        candle_count=120,
        provider="BiQuote",
        feed="spot",
        evidence=tuple(evidence),
        detector_issues=tuple(issues),
        reasons=tuple(reasons),
    )


def test_report_exports_json_and_markdown_without_inventing_levels():
    pattern = PatternEvidence(
        pattern_name="Bullish Engulfing",
        detector_id="candlestick.engulfing",
        detector_version="1.0",
        symbol="BTCUSDT",
        timeframe="5m",
        status=SignalStatus.CONFIRMED,
        observed_at=NOW,
        evidence=("closed-candle body engulfment",),
        limitations=("two-candle heuristic",),
        levels=PriceLevels(),
    )
    report = build_research_report(
        [result(evidence=(pattern,))],
        generated_at=NOW,
    )

    payload = json.loads(report.to_json())
    assert payload["schema_version"] == 1
    assert payload["market"] == {"symbol": "BTCUSDT", "timeframe": "5m"}
    assert payload["evidence"][0]["levels"]["entry"] is None
    assert payload["research_boundary"].startswith("Descriptive research only")
    markdown = report.to_markdown()
    assert "Bullish Engulfing" in markdown
    assert "Price levels:** Not supplied" in markdown
    assert "does not establish predictive accuracy" in markdown


def test_report_deduplicates_evidence_and_detector_issues():
    issue = DetectorIssue("detector.x", "RuntimeError", "provider data unavailable")
    first = result(
        evidence=(),
        issues=(issue,),
        reasons=("History coverage is incomplete.",),
    )
    second = result(
        evidence=(),
        issues=(issue,),
        reasons=("History coverage is incomplete.",),
    )
    report = build_research_report([first, second], generated_at=NOW)
    assert len(report.detector_issues) == 1
    assert len(report.warnings) == 1
    assert report.status == "READY"


def test_report_marks_partial_if_any_scan_is_partial():
    report = build_research_report(
        [result(), result(status="PARTIAL")],
        generated_at=NOW,
    )
    assert report.status == "PARTIAL"


def test_report_rejects_mixed_series_and_naive_time():
    other = LiveScanResult(
        status="READY",
        symbol="ETHUSDT",
        timeframe="5m",
        as_of=NOW,
        last_closed_at=NOW,
        candle_count=10,
        provider="BiQuote",
        feed="spot",
    )
    with pytest.raises(ValueError, match="same symbol"):
        build_research_report([result(), other], generated_at=NOW)
    with pytest.raises(ValueError, match="timezone-aware"):
        build_research_report([result()], generated_at=datetime(2026, 12, 15))
