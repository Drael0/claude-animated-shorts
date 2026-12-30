"""Rule-based hook and structural retention analyzer (Phase 6).

Strictly reports measurable structural risks and suggestions from the script/edit
timeline. NEVER predicts viral performance, watch time, or view counts.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from engine.editing.timeline import EditTimeline


@dataclass
class RetentionFinding:
    """Single measurable structural finding or suggestion."""

    code: str
    severity: str  # "info" | "warning"
    message: str
    time_s: float = 0.0
    suggestion: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RetentionReport:
    """Structural pacing and continuity report (no viral/watch-time claims)."""

    total_duration_s: float
    shot_count: int
    hook_present_in_opening: bool
    opening_duration_s: float
    max_static_gap_s: float
    repeated_framing_count: int
    cliffhanger_present: bool
    findings: list[RetentionFinding] = field(default_factory=list)
    disclaimer: str = "Structural rule-based checks only; does NOT predict views, watch time, or virality."

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_duration_s": round(self.total_duration_s, 3),
            "shot_count": self.shot_count,
            "hook_present_in_opening": self.hook_present_in_opening,
            "opening_duration_s": round(self.opening_duration_s, 3),
            "max_static_gap_s": round(self.max_static_gap_s, 3),
            "repeated_framing_count": self.repeated_framing_count,
            "cliffhanger_present": self.cliffhanger_present,
            "findings": [f.to_dict() for f in self.findings],
            "disclaimer": self.disclaimer,
        }


def analyze_retention(
    timeline: EditTimeline,
    *,
    hook_window_s: float = 3.0,
    max_gap_before_warning_s: float = 12.0,
) -> RetentionReport:
    """Inspect an ``EditTimeline`` for measurable structural pacing/hook risks."""
    clips = timeline.clips
    findings: list[RetentionFinding] = []
    if not clips:
        return RetentionReport(
            total_duration_s=0.0,
            shot_count=0,
            hook_present_in_opening=False,
            opening_duration_s=0.0,
            max_static_gap_s=0.0,
            repeated_framing_count=0,
            cliffhanger_present=False,
            findings=[RetentionFinding("EMPTY_TIMELINE", "warning", "Timeline contains no clips.")],
        )

    opening = clips[0]
    hook_ok = (
        opening.is_hook
        or opening.duration_s <= hook_window_s + 0.5
        or opening.shot_type in ("extreme_closeup", "closeup", "insert", "low_angle")
    )
    if not hook_ok:
        findings.append(
            RetentionFinding(
                code="WEAK_OPENING_HOOK",
                severity="warning",
                time_s=0.0,
                message=f"Opening shot lasts {opening.duration_s:.1f}s without an explicit hook tag or tight framing.",
                suggestion="Consider introducing an early visual hook or trimming the opening below ~3.0s.",
            )
        )

    # Check long gaps without narrative beat/location/framing change
    max_gap = 0.0
    for c in clips:
        if c.is_cliffhanger or c.beat_kind in ("atmosphere", "reaction"):
            # Intentional atmospheric/reaction holds are reported as info, not forced cuts
            if c.duration_s > max_gap_before_warning_s:
                findings.append(
                    RetentionFinding(
                        code="LONG_HOLD_INTENTIONAL",
                        severity="info",
                        time_s=c.start_s,
                        message=f"Shot {c.clip_id} holds for {c.duration_s:.1f}s ({c.beat_kind}).",
                        suggestion="Confirm the silence/tension carries narrative weight.",
                    )
                )
        elif c.duration_s > max_gap_before_warning_s:
            findings.append(
                RetentionFinding(
                    code="LONG_STATIC_SEGMENT",
                    severity="warning",
                    time_s=c.start_s,
                    message=f"Shot {c.clip_id} lasts {c.duration_s:.1f}s without a new beat or framing change.",
                    suggestion="Consider adding an insert shot, subtle reveal, or reaction cut if pacing drags.",
                )
            )
        max_gap = max(max_gap, c.duration_s)

    # Repeated consecutive framing check
    repeats = 0
    for prev, cur in zip(clips, clips[1:]):
        if prev.location_id == cur.location_id and prev.shot_type == cur.shot_type and not cur.is_insert:
            repeats += 1
            findings.append(
                RetentionFinding(
                    code="REPEATED_FRAMING",
                    severity="warning",
                    time_s=cur.start_s,
                    message=f"Back-to-back '{cur.shot_type}' in '{cur.location_id}' ({prev.clip_id} -> {cur.clip_id}).",
                    suggestion="Vary shot scale or insert a visual detail for clearer progression.",
                )
            )

    cliff_ok = any(c.is_cliffhanger for c in clips[-2:]) or clips[-1].beat_kind in ("reaction", "symbolic")
    if not cliff_ok:
        findings.append(
            RetentionFinding(
                code="NO_CLOSING_HOOK",
                severity="info",
                time_s=clips[-1].start_s,
                message="Final shot has no explicit cliffhanger tag or reaction/symbolic beat.",
                suggestion="Optional: add a brief closing beat or visual bridge to the next episode.",
            )
        )

    return RetentionReport(
        total_duration_s=timeline.total_duration_s,
        shot_count=len(clips),
        hook_present_in_opening=hook_ok,
        opening_duration_s=opening.duration_s,
        max_static_gap_s=max_gap,
        repeated_framing_count=repeats,
        cliffhanger_present=cliff_ok,
        findings=findings,
    )
