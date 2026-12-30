"""Story-independent editing and pacing engine (Phase 6)."""

from engine.editing.pacing import PacingContext, PacingDecision, compute_pacing_decision
from engine.editing.timeline import (
    BrandingCard,
    EditClip,
    EditTimeline,
    TransitionKind,
    build_edit_timeline,
)

__all__ = [
    "BrandingCard",
    "EditClip",
    "EditTimeline",
    "PacingContext",
    "PacingDecision",
    "TransitionKind",
    "build_edit_timeline",
    "compute_pacing_decision",
]
