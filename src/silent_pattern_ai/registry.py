"""Explicit detector registry; no third-party detector is auto-loaded."""

from __future__ import annotations

from .detectors import PatternDetector


class DetectorRegistry:
    def __init__(self) -> None:
        self._detectors: dict[str, PatternDetector] = {}

    def register(self, detector: PatternDetector) -> None:
        detector_id = detector.detector_id.strip()
        version = detector.version.strip()
        if not detector_id or not version:
            raise ValueError("detector_id and version must be non-empty")
        if detector_id in self._detectors:
            raise ValueError(f"detector already registered: {detector_id}")
        self._detectors[detector_id] = detector

    def get(self, detector_id: str) -> PatternDetector:
        try:
            return self._detectors[detector_id]
        except KeyError as exc:
            raise KeyError(f"unknown detector: {detector_id}") from exc

    def list_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._detectors))
