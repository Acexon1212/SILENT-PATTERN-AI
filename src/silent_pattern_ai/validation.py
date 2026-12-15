"""Chronological validation and resampling diagnostics for research experiments.

These utilities do not fetch candles, create strategy signals, execute trades, or
run a historical strategy backtest. They operate only on caller-supplied indices
or already-computed return observations.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from math import ceil, isfinite


@dataclass(frozen=True, slots=True)
class ChronologicalSplit:
    """Half-open train/test index ranges with an explicit embargo gap."""

    train_start: int
    train_end: int
    test_start: int
    test_end: int
    embargo_bars: int


@dataclass(frozen=True, slots=True)
class WalkForwardFold:
    """One chronological walk-forward fold; all end indices are exclusive."""

    fold: int
    train_start: int
    train_end: int
    test_start: int
    test_end: int
    embargo_bars: int


@dataclass(frozen=True, slots=True)
class BootstrapMeanInterval:
    """Percentile bootstrap interval for the mean of supplied observations."""

    mean: float
    lower: float
    upper: float
    confidence_level: float
    resamples: int
    seed: int


@dataclass(frozen=True, slots=True)
class MonteCarloSummary:
    """Summary of IID-with-replacement resampling of supplied period returns."""

    paths: int
    steps_per_path: int
    seed: int
    terminal_equity_p05: float
    terminal_equity_p50: float
    terminal_equity_p95: float
    max_drawdown_p50: float
    max_drawdown_p95: float
    assumption: str = "Observed period returns are independently resampled with replacement."


def chronological_holdout(
    sample_count: int,
    *,
    test_fraction: float = 0.2,
    embargo_bars: int = 0,
) -> ChronologicalSplit:
    """Reserve the final chronological block as untouched out-of-sample data."""
    if sample_count < 3:
        raise ValueError("sample_count must be at least 3")
    if not isfinite(test_fraction) or not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1")
    if embargo_bars < 0:
        raise ValueError("embargo_bars must be non-negative")
    test_count = max(1, ceil(sample_count * test_fraction))
    train_end = sample_count - test_count - embargo_bars
    test_start = train_end + embargo_bars
    if train_end < 1 or test_start >= sample_count:
        raise ValueError("not enough samples for the requested train, embargo and test split")
    return ChronologicalSplit(0, train_end, test_start, sample_count, embargo_bars)


def walk_forward_folds(
    sample_count: int,
    *,
    initial_train_size: int,
    test_size: int,
    step_size: int | None = None,
    expanding: bool = True,
    max_train_size: int | None = None,
    embargo_bars: int = 0,
) -> tuple[WalkForwardFold, ...]:
    """Build non-overlapping chronological test folds.

    The train range is expanding by default. Set expanding=False and provide
    max_train_size for a rolling training window. Incomplete final test windows
    are omitted rather than silently changing fold sizes.
    """
    if sample_count < 1 or initial_train_size < 1 or test_size < 1:
        raise ValueError("sample_count, initial_train_size and test_size must be positive")
    step = test_size if step_size is None else step_size
    if step < test_size:
        raise ValueError("step_size must be at least test_size to prevent overlapping test folds")
    if embargo_bars < 0:
        raise ValueError("embargo_bars must be non-negative")
    if not expanding and (max_train_size is None or max_train_size < 1):
        raise ValueError("rolling windows require a positive max_train_size")
    if expanding and max_train_size is not None:
        raise ValueError("max_train_size is only valid for rolling windows")

    folds: list[WalkForwardFold] = []
    train_end = initial_train_size
    fold_number = 1
    while True:
        test_start = train_end + embargo_bars
        test_end = test_start + test_size
        if test_end > sample_count:
            break
        train_start = 0 if expanding else max(0, train_end - int(max_train_size))
        folds.append(
            WalkForwardFold(
                fold_number, train_start, train_end, test_start, test_end, embargo_bars
            )
        )
        train_end += step
        fold_number += 1
    if not folds:
        raise ValueError("not enough samples to create one complete walk-forward test fold")
    return tuple(folds)


def _percentile(sorted_values: Sequence[float], probability: float) -> float:
    position = (len(sorted_values) - 1) * probability
    lower_index = int(position)
    upper_index = min(lower_index + 1, len(sorted_values) - 1)
    weight = position - lower_index
    return sorted_values[lower_index] * (1 - weight) + sorted_values[upper_index] * weight


def bootstrap_mean_interval(
    observations: Sequence[float],
    *,
    confidence_level: float = 0.95,
    resamples: int = 2_000,
    seed: int = 0,
) -> BootstrapMeanInterval:
    """Estimate sampling uncertainty around a mean using seeded percentile bootstrap."""
    values = tuple(float(value) for value in observations)
    if len(values) < 2 or any(not isfinite(value) for value in values):
        raise ValueError("at least two finite observations are required")
    if not isfinite(confidence_level) or not 0 < confidence_level < 1:
        raise ValueError("confidence_level must be between 0 and 1")
    if resamples < 100:
        raise ValueError("resamples must be at least 100")
    if seed < 0:
        raise ValueError("seed must be non-negative")

    rng = random.Random(seed)
    count = len(values)
    means = sorted(
        sum(values[rng.randrange(count)] for _ in range(count)) / count
        for _ in range(resamples)
    )
    tail = (1 - confidence_level) / 2
    return BootstrapMeanInterval(
        mean=sum(values) / count,
        lower=_percentile(means, tail),
        upper=_percentile(means, 1 - tail),
        confidence_level=confidence_level,
        resamples=resamples,
        seed=seed,
    )


def monte_carlo_return_resampling(
    period_returns: Sequence[float],
    *,
    starting_equity: float = 10_000.0,
    paths: int = 2_000,
    seed: int = 0,
) -> MonteCarloSummary:
    """Resample observed period returns to expose path/order sensitivity.

    Returns are decimal fractions (0.01 means +1%). This is a robustness
    diagnostic, not a strategy backtest or a forecast. It assumes IID returns
    and therefore cannot preserve serial dependence, volatility clustering,
    regime changes, liquidity constraints, or execution costs not already
    reflected in the supplied returns.
    """
    returns = tuple(float(value) for value in period_returns)
    if not returns or any(not isfinite(value) or value <= -1 for value in returns):
        raise ValueError("period_returns must be non-empty, finite and greater than -1")
    if not isfinite(starting_equity) or starting_equity <= 0:
        raise ValueError("starting_equity must be finite and positive")
    if paths < 100:
        raise ValueError("paths must be at least 100")
    if seed < 0:
        raise ValueError("seed must be non-negative")

    rng = random.Random(seed)
    terminal_values: list[float] = []
    drawdowns: list[float] = []
    for _ in range(paths):
        equity = starting_equity
        peak = equity
        max_drawdown = 0.0
        for _ in returns:
            equity *= 1 + returns[rng.randrange(len(returns))]
            peak = max(peak, equity)
            max_drawdown = max(max_drawdown, (peak - equity) / peak)
        terminal_values.append(equity)
        drawdowns.append(max_drawdown)

    terminal_values.sort()
    drawdowns.sort()
    return MonteCarloSummary(
        paths=paths,
        steps_per_path=len(returns),
        seed=seed,
        terminal_equity_p05=_percentile(terminal_values, 0.05),
        terminal_equity_p50=_percentile(terminal_values, 0.50),
        terminal_equity_p95=_percentile(terminal_values, 0.95),
        max_drawdown_p50=_percentile(drawdowns, 0.50),
        max_drawdown_p95=_percentile(drawdowns, 0.95),
    )
