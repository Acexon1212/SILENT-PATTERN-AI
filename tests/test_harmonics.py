from datetime import UTC, datetime, timedelta

import pytest

from silent_pattern_ai.harmonics import detect_gartley_patterns
from silent_pattern_ai.market_structure import SwingPoint


def test_detects_confirmed_bullish_gartley_ratio_sequence():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    prices = [100, 200, 138.2, 176.38, 121.46]
    kinds = ["LOW", "HIGH", "LOW", "HIGH", "LOW"]
    swings = [
        SwingPoint(kind, price, start + timedelta(hours=i),
                   start + timedelta(hours=i + 1), i)
        for i, (kind, price) in enumerate(zip(kinds, prices, strict=True))
    ]
    patterns = detect_gartley_patterns(swings, as_of=start + timedelta(hours=6))
    assert len(patterns) == 1
    assert patterns[0].name == "GARTLEY"
    assert patterns[0].direction == "BULLISH"


def test_harmonic_detector_rejects_unconfirmed_future_pivot():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    swings = [
        SwingPoint(kind, price, start + timedelta(hours=i),
                   start + timedelta(hours=i + 2), i)
        for i, (kind, price) in enumerate(zip(
            ["LOW", "HIGH", "LOW", "HIGH", "LOW"],
            [100, 200, 138.2, 176.38, 121.46], strict=True
        ))
    ]
    with pytest.raises(ValueError, match="future"):
        detect_gartley_patterns(swings, as_of=start + timedelta(hours=5))


def test_detects_bat_pattern_family():
    from silent_pattern_ai.harmonics import detect_harmonic_patterns

    start = datetime(2026, 1, 1, tzinfo=UTC)
    prices = [100, 200, 155, 190, 111.4]
    kinds = ["LOW", "HIGH", "LOW", "HIGH", "LOW"]
    swings = [
        SwingPoint(kind, price, start + timedelta(hours=i),
                   start + timedelta(hours=i + 1), i)
        for i, (kind, price) in enumerate(zip(kinds, prices, strict=True))
    ]
    patterns = detect_harmonic_patterns(
        swings, as_of=start + timedelta(hours=6), patterns=("BAT",)
    )
    assert len(patterns) == 1
    assert patterns[0].name == "BAT"
    assert patterns[0].direction == "BULLISH"


def _swings(prices):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    kinds = ["LOW", "HIGH", "LOW", "HIGH", "LOW"]
    return [
        SwingPoint(kind, price, start + timedelta(hours=i),
                   start + timedelta(hours=i + 1), i)
        for i, (kind, price) in enumerate(zip(kinds, prices, strict=True))
    ]


def test_detects_shark_using_its_own_four_ratio_template():
    from silent_pattern_ai.harmonics import detect_harmonic_patterns

    swings = _swings([100, 200, 150, 206.5, 87])
    patterns = detect_harmonic_patterns(
        swings, as_of=swings[-1].confirmed_at, patterns=("SHARK",), tolerance=0.02
    )
    assert len(patterns) == 1
    assert patterns[0].name == "SHARK"
    assert patterns[0].ratio_names == ("AB_XA", "BC_AB", "CD_BC", "AD_XA")
    assert patterns[0].direction == "BULLISH"


def test_detects_cypher_using_cd_to_xc_not_crab_or_gartley_ratios():
    from silent_pattern_ai.harmonics import detect_harmonic_patterns

    swings = _swings([100, 200, 130, 221, 125.894])
    patterns = detect_harmonic_patterns(
        swings, as_of=swings[-1].confirmed_at, patterns=("CYPHER",), tolerance=0.002
    )
    assert len(patterns) == 1
    assert patterns[0].name == "CYPHER"
    assert patterns[0].ratio_names == ("AB_XA", "BC_AB", "CD_XC")
    assert patterns[0].ratios[-1] == pytest.approx(0.786, abs=0.002)


def test_shark_and_cypher_reject_unconfirmed_future_pivots():
    from silent_pattern_ai.harmonics import detect_harmonic_patterns

    swings = _swings([100, 200, 150, 206.5, 87])
    with pytest.raises(ValueError, match="future"):
        detect_harmonic_patterns(
            swings, as_of=swings[-1].pivot_opened_at, patterns=("SHARK",)
        )
