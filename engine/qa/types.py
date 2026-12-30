"""Shared types for Unified Quality Assurance reporting (Phase 7)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

CheckStatus = Literal["PASS", "WARNING", "FAIL", "UNVERIFIED"]


@dataclass
class QACheck:
    """Single measurable QA check result."""

    category: str
    check_id: str
    status: CheckStatus
    message: str
    measured: Any = None
    threshold: Any = None
    critical: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class UnifiedQualityReport:
    """Aggregated QA report preserving every check (never hides failures behind one score)."""

    run_id: str
    series_id: str
    episode: int
    checks: list[QACheck] = field(default_factory=list)
    resource_summary: dict[str, Any] = field(default_factory=dict)
    export_blocked: bool = False
    block_reasons: list[str] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        out = {"PASS": 0, "WARNING": 0, "FAIL": 0, "UNVERIFIED": 0}
        for c in self.checks:
            out[c.status] = out.get(c.status, 0) + 1
        return out

    def category_summary(self) -> dict[str, dict[str, int]]:
        cats: dict[str, dict[str, int]] = {}
        for c in self.checks:
            cats.setdefault(c.category, {"PASS": 0, "WARNING": 0, "FAIL": 0, "UNVERIFIED": 0})
            cats[c.category][c.status] += 1
        return cats

    def finalize(self) -> "UnifiedQualityReport":
        self.block_reasons = [
            f"{c.category}:{c.check_id}: {c.message}"
            for c in self.checks
            if c.status == "FAIL" and c.critical
        ]
        self.export_blocked = bool(self.block_reasons)
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "series_id": self.series_id,
            "episode": self.episode,
            "counts": self.counts(),
            "category_summary": self.category_summary(),
            "export_blocked": self.export_blocked,
            "block_reasons": self.block_reasons,
            "resource_summary": self.resource_summary,
            "checks": [c.to_dict() for c in self.checks],
        }
