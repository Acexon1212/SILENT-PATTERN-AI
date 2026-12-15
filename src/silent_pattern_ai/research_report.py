"""Deterministic, provenance-preserving research report exports.

Reports summarize scanner output; they do not create signals, scores, prices,
probabilities, or performance claims.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .live_scanner import LiveScanResult


@dataclass(frozen=True, slots=True)
class ResearchReport:
    generated_at: datetime
    symbol: str
    timeframe: str
    status: str
    as_of: datetime | None
    last_closed_at: datetime | None
    candle_count: int
    provider: str | None
    feed: str | None
    evidence: tuple[dict[str, Any], ...]
    detector_issues: tuple[dict[str, str], ...]
    limitations: tuple[str, ...]
    warnings: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible representation with ISO-8601 timestamps."""
        return {
            "report_type": "SILENT_PATTERN_AI_RESEARCH",
            "schema_version": 1,
            "generated_at": self.generated_at.isoformat(),
            "market": {"symbol": self.symbol, "timeframe": self.timeframe},
            "status": self.status,
            "data": {
                "as_of": self.as_of.isoformat() if self.as_of else None,
                "last_closed_at": (
                    self.last_closed_at.isoformat() if self.last_closed_at else None
                ),
                "candle_count": self.candle_count,
                "provider": self.provider,
                "feed": self.feed,
            },
            "evidence": [dict(item) for item in self.evidence],
            "detector_issues": [dict(item) for item in self.detector_issues],
            "limitations": list(self.limitations),
            "warnings": list(self.warnings),
            "research_boundary": (
                "Descriptive research only. No probability, profitability, "
                "backtest result, trade recommendation, or execution is implied."
            ),
        }

    def to_json(self, *, indent: int = 2) -> str:
        if isinstance(indent, bool) or not isinstance(indent, int) or indent < 0:
            raise ValueError("indent must be a non-negative integer")
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)

    def to_markdown(self) -> str:
        """Render a portable Markdown report without inventing missing fields."""
        data_time = self.as_of.isoformat() if self.as_of else "Not available"
        closed_time = (
            self.last_closed_at.isoformat() if self.last_closed_at else "Not available"
        )
        lines = [
            f"# SILENT PATTERN AI — {self.symbol} research report",
            "",
            f"- **Timeframe:** {self.timeframe}",
            f"- **Report generated:** {self.generated_at.isoformat()}",
            f"- **Analysis cutoff:** {data_time}",
            f"- **Last closed candle:** {closed_time}",
            f"- **Status:** {self.status}",
            f"- **Candles in context:** {self.candle_count}",
            f"- **Provider:** {self.provider or 'Not available'}",
            f"- **Feed:** {self.feed or 'Not available'}",
            "",
            "## Confirmed detector evidence",
            "",
        ]
        if not self.evidence:
            lines.append("No detector evidence was emitted for this report.")
        else:
            for item in self.evidence:
                lines.extend([
                    f"### {item['pattern_name']}",
                    f"- **Status:** {item['status']}",
                    f"- **Detector:** {item['detector_id']} ({item['detector_version']})",
                    f"- **Observed:** {item['observed_at']}",
                    f"- **Evidence:** {', '.join(item['evidence']) or 'Not supplied'}",
                    f"- **Limitations:** {', '.join(item['evidence_limitations']) or 'Not supplied'}",
                ])
                levels = item["levels"]
                supplied = [
                    f"{name.upper()}={levels[name]}"
                    for name in ("entry", "tp1", "tp2", "stop_loss")
                    if levels[name] is not None
                ]
                lines.append(
                    f"- **Price levels:** {', '.join(supplied) if supplied else 'Not supplied'}"
                )
                lines.append("")
        lines.extend(["## Detector issues", ""])
        if not self.detector_issues:
            lines.append("None reported.")
        else:
            for issue in self.detector_issues:
                lines.append(
                    f"- **{issue['detector_id']}** — {issue['error_type']}: {issue['message']}"
                )
        lines.extend(["", "## Limitations", ""])
        lines.extend(f"- {item}" for item in self.limitations)
        lines.extend(["", "## Warnings", ""])
        if self.warnings:
            lines.extend(f"- {item}" for item in self.warnings)
        else:
            lines.append("None reported.")
        lines.extend([
            "",
            "---",
            ("**Research boundary:** This report is descriptive only. It does not "
             "establish predictive accuracy or profitability and is not a trade "
             "recommendation. No broker order or execution is performed."),
            "",
        ])
        return "\n".join(lines)


def build_research_report(
    results: tuple[LiveScanResult, ...] | list[LiveScanResult],
    *,
    generated_at: datetime,
) -> ResearchReport:
    """Build one report from chronological scan results for a single market series."""
    if generated_at.tzinfo is None or generated_at.utcoffset() is None:
        raise ValueError("generated_at must be timezone-aware")
    if not results:
        raise ValueError("at least one live scan result is required")

    first = results[0]
    if not first.symbol.strip() or not first.timeframe.strip():
        raise ValueError("scan results must identify a symbol and timeframe")
    symbol = first.symbol.strip().upper()
    timeframe = first.timeframe.strip().lower()
    for result in results:
        if result.symbol.strip().upper() != symbol:
            raise ValueError("all scan results must belong to the same symbol")
        if result.timeframe.strip().lower() != timeframe:
            raise ValueError("all scan results must belong to the same timeframe")
        if result.as_of and (
            result.as_of.tzinfo is None or result.as_of.utcoffset() is None
        ):
            raise ValueError("scan result timestamps must be timezone-aware")

    latest = max(
        (item for item in results if item.as_of is not None),
        key=lambda item: item.as_of,
        default=None,
    )
    providers = {item.provider for item in results if item.provider}
    feeds = {item.feed for item in results if item.feed}
    provider = next(iter(providers)) if len(providers) == 1 else None
    feed = next(iter(feeds)) if len(feeds) == 1 else None

    evidence_by_key: dict[tuple[str, str, str, datetime], dict[str, Any]] = {}
    issues_by_key: dict[tuple[str, str, str], dict[str, str]] = {}
    warnings: list[str] = []
    limitations = [
        "Detector evidence is descriptive and does not prove predictive value.",
        "Only the supplied scanner context is represented; this is not a complete market history.",
        "Missing price levels remain missing; this report does not calculate Entry, TP1, TP2 or Stop Loss.",
        "No confidence score, probability, strategy backtest or profitability metric is generated.",
    ]
    for result in results:
        warnings.extend(result.reasons)
        for item in result.evidence:
            key = (
                item.detector_id,
                item.detector_version,
                item.pattern_name,
                item.observed_at,
            )
            levels = item.levels
            evidence_by_key[key] = {
                "pattern_name": item.pattern_name,
                "detector_id": item.detector_id,
                "detector_version": item.detector_version,
                "symbol": item.symbol,
                "timeframe": item.timeframe,
                "status": item.status.value,
                "observed_at": item.observed_at.isoformat(),
                "evidence": list(item.evidence),
                "evidence_limitations": list(item.limitations),
                "levels": {
                    "entry": levels.entry,
                    "tp1": levels.tp1,
                    "tp2": levels.tp2,
                    "stop_loss": levels.stop_loss,
                    "risk_reward_tp1": levels.risk_reward_tp1,
                    "risk_reward_tp2": levels.risk_reward_tp2,
                },
            }
        for issue in result.detector_issues:
            key = (issue.detector_id, issue.error_type, issue.message)
            issues_by_key[key] = {
                "detector_id": issue.detector_id,
                "error_type": issue.error_type,
                "message": issue.message,
            }

    statuses = {item.status for item in results}
    if "PARTIAL" in statuses:
        status = "PARTIAL"
    elif "READY" in statuses:
        status = "READY"
    elif "WAIT" in statuses:
        status = "WAIT"
    elif "SEEDED" in statuses:
        status = "SEEDED"
    else:
        status = "UNASSESSED"

    return ResearchReport(
        generated_at=generated_at,
        symbol=symbol,
        timeframe=timeframe,
        status=status,
        as_of=latest.as_of if latest else None,
        last_closed_at=latest.last_closed_at if latest else None,
        candle_count=max(item.candle_count for item in results),
        provider=provider,
        feed=feed,
        evidence=tuple(
            evidence_by_key[key] for key in sorted(evidence_by_key)
        ),
        detector_issues=tuple(
            issues_by_key[key] for key in sorted(issues_by_key)
        ),
        limitations=tuple(limitations),
        warnings=tuple(dict.fromkeys(warnings)),
    )
