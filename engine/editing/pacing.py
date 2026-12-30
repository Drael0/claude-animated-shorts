"""Story-independent pacing engine (Phase 6).

Avoids mechanical 2-4s slicing. Computes shot duration multipliers and
hold/silence allowances from narrative importance, emotional intensity,
tension, speech rate, silent actions, camera motion, and style pacing.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from engine.schema.types import BeatKind


@dataclass
class PacingContext:
    """Inputs describing a single beat's dramatic and rhythmic weight."""

    beat_kind: BeatKind = "direct"
    importance: float = 0.5  # 0..1
    emotion_intensity: float = 0.4  # 0..1
    tension: float = 0.4  # 0..1
    speech_words_per_sec: float = 2.4
    is_silent_action: bool = False
    camera_motion: str = "static"
    style_pacing: str = "measured"  # "slow" | "measured" | "energetic"
    is_hook: bool = False
    is_cliffhanger: bool = False


@dataclass
class PacingDecision:
    """Recommended duration multiplier and transition feel for one shot."""

    duration_multiplier: float
    allow_silence_tail_s: float
    recommended_transition: str  # "cut" | "crossfade" | "dip_black" | "j_cut" | "l_cut"
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_pacing_decision(ctx: PacingContext) -> PacingDecision:
    """Compute a dramatic duration multiplier without forcing uniform shot lengths."""
    base = {"slow": 1.25, "measured": 1.0, "energetic": 0.78}.get(ctx.style_pacing, 1.0)
    # Fast speech gently tightens direct narration beats; slow/suspenseful scenes breathe longer
    speech_mod = 1.0
    if ctx.beat_kind == "direct":
        if ctx.speech_words_per_sec > 3.1:
            speech_mod = 0.88
        elif ctx.speech_words_per_sec < 1.8:
            speech_mod = 1.12

    weight = 0.85 + 0.35 * max(0.0, min(1.0, ctx.importance))
    tension_hold = 1.0
    silence_tail = 0.0
    rationale_parts: list[str] = [f"style={ctx.style_pacing}"]

    if ctx.is_hook:
        weight = min(weight, 0.90)
        rationale_parts.append("hook_tighten")
    if ctx.is_cliffhanger:
        tension_hold = 1.22
        silence_tail = 0.65
        rationale_parts.append("cliffhanger_hold")
    elif ctx.beat_kind in ("atmosphere", "reaction") and max(ctx.tension, ctx.emotion_intensity) >= 0.7:
        tension_hold = 1.32
        silence_tail = 0.45
        rationale_parts.append("high_tension_hold")
    elif ctx.is_silent_action:
        tension_hold = 1.12
        silence_tail = 0.25
        rationale_parts.append("silent_action_breathe")

    if ctx.camera_motion == "static" and ctx.tension >= 0.65:
        rationale_parts.append("static_tension")

    mul = round(max(0.55, min(2.15, base * weight * speech_mod * tension_hold)), 3)

    if ctx.is_cliffhanger:
        trans = "dip_black"
    elif ctx.beat_kind == "atmosphere" and ctx.tension >= 0.6:
        trans = "j_cut"
    elif ctx.beat_kind == "reaction" and ctx.emotion_intensity >= 0.7:
        trans = "l_cut"
    elif ctx.style_pacing == "energetic":
        trans = "cut"
    else:
        trans = "crossfade" if ctx.is_silent_action else "cut"

    return PacingDecision(
        duration_multiplier=mul,
        allow_silence_tail_s=round(silence_tail, 3),
        recommended_transition=trans,
        rationale=",".join(rationale_parts),
    )
