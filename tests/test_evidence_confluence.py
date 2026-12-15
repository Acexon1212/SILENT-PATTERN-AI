from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.evidence_confluence import (
    ConfluenceEvidence,
    aggregate_confluence,
)

NOW = datetime(2026, 12, 15, 12, tzinfo=UTC)


def item(
    evidence_id,
    group,
    direction="BULLISH",
    *,
    status="CONFIRMED",
    observed_at=NOW,
    symbol="BTCUSDT",
):
    return ConfluenceEvidence(
        evidence_id, "detector-" + evidence_id, "technical", group,
        symbol, "15m", direction, status, observed_at,
    )


def test_correlated_evidence_in_one_group_counts_as_one_group():
    report = aggregate_confluence(
        [item("ema20", "trend"), item("ema50", "trend"), item("macd", "momentum")],
        symbol="BTCUSDT",
        as_of=NOW,
    )
    assert report.status == "ALIGNED"
    assert report.direction == "BULLISH"
    assert report.bullish_groups == ("momentum", "trend")
    assert not hasattr(report, "score")
    assert not hasattr(report, "probability")


def test_opposing_independent_groups_produce_conflict_not_a_score():
    report = aggregate_confluence(
        [item("structure", "structure"), item("momentum", "momentum", "BEARISH")],
        symbol="BTCUSDT",
        as_of=NOW,
    )
    assert report.status == "CONFLICT"
    assert report.direction == "MIXED"


def test_conflicting_evidence_inside_one_group_is_excluded():
    report = aggregate_confluence(
        [item("ema", "trend"), item("macd", "trend", "BEARISH")],
        symbol="BTCUSDT",
        as_of=NOW,
    )
    assert report.status == "WAIT"
    assert report.internally_conflicted_groups == ("trend",)


def test_unconfirmed_and_future_evidence_are_ignored():
    report = aggregate_confluence(
        [
            item("developing", "a", status="DEVELOPING"),
            item("future", "b", observed_at=NOW + timedelta(seconds=1)),
        ],
        symbol="BTCUSDT",
        as_of=NOW,
    )
    assert report.status == "WAIT"
    assert report.ignored_evidence_ids == ("developing", "future")


def test_neutral_groups_are_reported_without_directional_vote():
    report = aggregate_confluence(
        [item("neutral", "volatility", "NEUTRAL")],
        symbol="BTCUSDT",
        as_of=NOW,
    )
    assert report.status == "WAIT"
    assert report.neutral_groups == ("volatility",)


def test_duplicate_evidence_id_is_deduplicated():
    record = item("same", "trend")
    report = aggregate_confluence([record, record], symbol="BTCUSDT", as_of=NOW)
    assert report.accepted_evidence_ids == ("same",)


def test_conflicting_duplicate_id_is_rejected():
    with pytest.raises(ValueError, match="conflicting records"):
        aggregate_confluence(
            [item("same", "trend"), item("same", "momentum", "BEARISH")],
            symbol="BTCUSDT",
            as_of=NOW,
        )


def test_wrong_symbol_and_naive_timestamp_are_rejected():
    with pytest.raises(ValueError, match="requested symbol"):
        aggregate_confluence([item("eth", "trend", symbol="ETHUSDT")],
                             symbol="BTCUSDT", as_of=NOW)
    naive = datetime(2026, 12, 15, 12)
    with pytest.raises(ValueError, match="timezone-aware"):
        aggregate_confluence([], symbol="BTCUSDT", as_of=naive)


def test_invalid_direction_is_rejected():
    with pytest.raises(ValueError, match="direction"):
        aggregate_confluence([item("bad", "trend", "UP")],
                             symbol="BTCUSDT", as_of=NOW)
