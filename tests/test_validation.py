from itertools import pairwise
from math import isclose

import pytest

from silent_pattern_ai.validation import (
    bootstrap_mean_interval,
    chronological_holdout,
    monte_carlo_return_resampling,
    walk_forward_folds,
)


def test_chronological_holdout_keeps_final_block_out_of_sample():
    split = chronological_holdout(100, test_fraction=0.2, embargo_bars=3)
    assert (split.train_start, split.train_end) == (0, 77)
    assert (split.test_start, split.test_end) == (80, 100)
    assert split.train_end + split.embargo_bars == split.test_start


def test_holdout_rejects_impossible_or_invalid_inputs():
    with pytest.raises(ValueError):
        chronological_holdout(10, test_fraction=0.0)
    with pytest.raises(ValueError):
        chronological_holdout(10, test_fraction=0.5, embargo_bars=6)


def test_expanding_walk_forward_folds_are_ordered_and_disjoint():
    folds = walk_forward_folds(
        40, initial_train_size=10, test_size=5, step_size=5, embargo_bars=2
    )
    assert len(folds) == 5
    assert folds[0].train_start == 0
    assert folds[0].train_end == 10
    assert folds[0].test_start == 12
    assert folds[0].test_end == 17
    for previous, current in pairwise(folds):
        assert current.train_end > previous.train_end
        assert current.test_start >= previous.test_end
        assert current.train_end + current.embargo_bars == current.test_start


def test_rolling_walk_forward_caps_training_window():
    folds = walk_forward_folds(
        50, initial_train_size=15, test_size=5, expanding=False, max_train_size=10
    )
    assert folds[0].train_start == 5
    assert folds[0].train_end == 15
    assert folds[-1].train_end - folds[-1].train_start == 10


def test_walk_forward_rejects_overlapping_test_windows_and_missing_capacity():
    with pytest.raises(ValueError, match="overlapping"):
        walk_forward_folds(100, initial_train_size=20, test_size=10, step_size=5)
    with pytest.raises(ValueError, match="rolling"):
        walk_forward_folds(100, initial_train_size=20, test_size=10, expanding=False)


def test_bootstrap_interval_is_reproducible_and_contains_sample_mean():
    result = bootstrap_mean_interval([1, 2, 3, 4, 5], resamples=500, seed=42)
    repeated = bootstrap_mean_interval([1, 2, 3, 4, 5], resamples=500, seed=42)
    assert result == repeated
    assert result.lower <= result.mean <= result.upper
    assert isclose(result.mean, 3.0)


def test_bootstrap_rejects_nonfinite_or_too_few_observations():
    with pytest.raises(ValueError):
        bootstrap_mean_interval([1])
    with pytest.raises(ValueError):
        bootstrap_mean_interval([1, float("nan")])


def test_monte_carlo_resampling_is_reproducible_and_reports_drawdown():
    result = monte_carlo_return_resampling([0.02, -0.01, 0.015, -0.005], paths=500, seed=7)
    repeated = monte_carlo_return_resampling([0.02, -0.01, 0.015, -0.005], paths=500, seed=7)
    assert result == repeated
    assert result.terminal_equity_p05 <= result.terminal_equity_p50
    assert result.terminal_equity_p50 <= result.terminal_equity_p95
    assert 0 <= result.max_drawdown_p50 <= result.max_drawdown_p95 < 1
    assert result.steps_per_path == 4


def test_monte_carlo_rejects_invalid_returns_and_equity():
    with pytest.raises(ValueError):
        monte_carlo_return_resampling([])
    with pytest.raises(ValueError):
        monte_carlo_return_resampling([-1.0, 0.02])
    with pytest.raises(ValueError):
        monte_carlo_return_resampling([0.01], starting_equity=0)
