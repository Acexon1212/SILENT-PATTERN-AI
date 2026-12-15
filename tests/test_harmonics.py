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
