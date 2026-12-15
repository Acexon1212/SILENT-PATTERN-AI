"""Named multi-timeframe pairings matching the documented trading workflows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .coverage import CoverageReport
    from .models import Candle, PatternEvidence


@dataclass(frozen=True, slots=True)
class TimeframePreset:
    """Explicit context, structure/setup and execution roles for one workflow."""

    name: str
    context_timeframes: tuple[str, ...]
    structure_timeframes: tuple[str, ...] = ()
    setup_timeframes: tuple[str, ...] = ()
    execution_timeframes: tuple[str, ...] = ()

    @property
    def required_timeframes(self) -> tuple[str, ...]:
        """Return the unique timeframes required by this preset, in role order."""
        return tuple(dict.fromkeys(
            self.context_timeframes
            + self.structure_timeframes
            + self.setup_timeframes
            + self.execution_timeframes
        ))


CLASSIC_INTRADAY = TimeframePreset(
    name="CLASSIC_INTRADAY",
    context_timeframes=("1h",),
    structure_timeframes=("15m",),
    execution_timeframes=("5m",),
)

FAST_CONTEXT_TIMEFRAMES = ("1h", "15m")
FAST_EXECUTION_TIMEFRAMES = ("5m", "1m")
SLOW_CONTEXT_TIMEFRAMES = ("1d", "4h")
SLOW_SETUP_TIMEFRAMES = ("30m", "15m")


def fast_preset(*, context_timeframe: str, execution_timeframe: str) -> TimeframePreset:
    """Select the requested context and entry pair for fast-paced/scalping use."""
    context = context_timeframe.strip().lower()
    execution = execution_timeframe.strip().lower()
    if context not in FAST_CONTEXT_TIMEFRAMES:
        raise ValueError("fast context timeframe must be 1h or 15m")
    if execution not in FAST_EXECUTION_TIMEFRAMES:
        raise ValueError("fast execution timeframe must be 5m or 1m")
    return TimeframePreset(
        name="FAST_PACED",
        context_timeframes=(context,),
        execution_timeframes=(execution,),
    )


def slower_intraday_preset(*, context_timeframe: str, setup_timeframe: str) -> TimeframePreset:
    """Select daily/4H context and 30M/15M setup timeframe for slower intraday."""
    context = context_timeframe.strip().lower()
    setup = setup_timeframe.strip().lower()
    if context not in SLOW_CONTEXT_TIMEFRAMES:
        raise ValueError("slower context timeframe must be 1d or 4h")
    if setup not in SLOW_SETUP_TIMEFRAMES:
        raise ValueError("slower setup timeframe must be 30m or 15m")
    return TimeframePreset(
        name="SLOWER_INTRADAY",
        context_timeframes=(context,),
        setup_timeframes=(setup,),
    )


def analyze_timeframe_preset(
    candles_by_timeframe: Mapping[str, Sequence[Candle]],
    *,
    as_of: datetime,
    preset: TimeframePreset,
    coverage_by_timeframe: Mapping[str, CoverageReport] | None = None,
    pattern_evidence_by_timeframe: Mapping[str, Sequence[PatternEvidence]] | None = None,
):
    """Analyze only the selected preset's timeframes; context alone sets context bias."""
    from .multi_timeframe import analyze_multi_timeframe

    return analyze_multi_timeframe(
        candles_by_timeframe,
        as_of=as_of,
        required_timeframes=preset.required_timeframes,
        bias_timeframes=preset.context_timeframes,
        coverage_by_timeframe=coverage_by_timeframe,
        pattern_evidence_by_timeframe=pattern_evidence_by_timeframe,
    )
