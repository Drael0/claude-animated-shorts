"""Story-independent Director engine.

The Director decides HOW to film user-supplied story beats using:
- ``NarrativeBeat`` list (the story itself — never rewritten or invented)
- ``EpisodeBrief`` (mandatory voiceover + optional creative guidance)
- ``StyleProfile`` (pacing, camera language, mood)
- ``WorldState``, ``CharacterSheet``s, ``LocationSheet``s (continuity context)

It supports direct narration beats, character reactions, silent actions,
symbolic/atmospheric shots, intentionally long static holds, and visual
transitions while preventing repetitive framing runs.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from engine.camera import (
    ALL_SHOT_TYPES,
    CameraMotion,
    CameraSpec,
    ImpulseShake,
    RackFocus,
    TransitionSpec,
    build_shot_camera,
)
from engine.schema.types import (
    BeatKind,
    CharacterSheet,
    EpisodeBrief,
    LocationSheet,
    ProjectSettings,
    SceneEvent,
    ScenePlan,
    ShotPlan,
    ShotType,
    StyleProfile,
    WorldState,
)


@dataclass
class NarrativeBeat:
    """User/script-supplied story beat (Director films it; never alters story events)."""

    beat_id: str
    location_id: str
    duration_hint_s: float
    beat_kind: BeatKind = "direct"
    characters: list[str] = field(default_factory=list)
    focus_character: str | None = None
    visible_doors: dict[str, str] = field(default_factory=dict)
    visible_objects: list[str] = field(default_factory=list)
    events: list[SceneEvent] = field(default_factory=list)
    importance: float = 0.5  # 0..1
    emotion_intensity: float = 0.4  # 0..1
    preferred_shot_type: ShotType | None = None
    silent: bool = False
    has_impact: bool = False
    notes: str = ""


@dataclass
class DirectorPlan:
    """Combined visual plan emitted by DirectorialEngine."""

    scene_plan: ScenePlan
    camera_specs: dict[str, CameraSpec]
    transitions: dict[str, TransitionSpec]
    preserved_beat_ids: list[str]
    unverified_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "scene_plan": self.scene_plan.to_dict(),
            "camera_specs": {k: v.to_dict() for k, v in self.camera_specs.items()},
            "transitions": {k: v.to_dict() for k, v in self.transitions.items()},
            "preserved_beat_ids": list(self.preserved_beat_ids),
            "unverified_notes": list(self.unverified_notes),
        }


# Pacing multiplier driven by StyleProfile.pacing
_PACING_FACTOR = {
    "slow": 1.25,
    "measured": 1.0,
    "energetic": 0.78,
}

# Candidate shot types per beat_kind (before avoiding repetition)
_BEAT_SHOT_PREFERENCES: dict[BeatKind, list[ShotType]] = {
    "direct": ["medium", "wide", "ots", "low_angle", "tracking"],
    "reaction": ["closeup", "extreme_closeup", "medium"],
    "silent_action": ["tracking", "wide", "medium", "pov", "insert"],
    "symbolic": ["insert", "extreme_closeup", "high_angle", "low_angle"],
    "atmosphere": ["establishing", "wide", "high_angle", "medium"],
}


class DirectorialEngine:
    """Plans camera framing, motion, duration, and transitions from story inputs."""

    def __init__(
        self,
        *,
        characters: dict[str, CharacterSheet],
        locations: dict[str, LocationSheet],
        style: StyleProfile,
        project: ProjectSettings,
    ) -> None:
        self.characters = characters
        self.locations = locations
        self.style = style
        self.project = project

    def _compute_duration(self, beat: NarrativeBeat) -> float:
        factor = _PACING_FACTOR.get(self.style.pacing, 1.0)
        weight = 0.85 + 0.30 * max(0.0, min(1.0, beat.importance))
        # Silent tension/atmosphere holds are allowed to breathe longer
        silent_bonus = 1.15 if (beat.silent and beat.beat_kind in ("atmosphere", "reaction", "symbolic")) else 1.0
        dur = beat.duration_hint_s * factor * weight * silent_bonus
        return round(max(0.8, dur), 3)

    def _choose_shot_type(
        self,
        beat: NarrativeBeat,
        index: int,
        prev_shots: list[tuple[str, ShotType]],
        avoid_tokens: set[str],
    ) -> ShotType:
        if beat.preferred_shot_type and beat.preferred_shot_type in ALL_SHOT_TYPES:
            return beat.preferred_shot_type

        if index == 0 and beat.beat_kind in ("atmosphere", "direct") and not beat.focus_character:
            return "establishing"

        candidates = list(_BEAT_SHOT_PREFERENCES.get(beat.beat_kind, ["medium", "wide"]))
        # Prioritize shot types listed in StyleProfile.camera_language
        lang = [s for s in self.style.camera_language if s in ALL_SHOT_TYPES]
        if lang:
            candidates.sort(key=lambda s: (0 if s in lang else 1))

        # Avoid forbidden terms from CreativeBrief.avoid
        filtered = [s for s in candidates if s.lower() not in avoid_tokens]
        if filtered:
            candidates = filtered

        # Prevent repeating the same (location_id, shot_type) back-to-back whenever possible
        last_sig = prev_shots[-1] if prev_shots else None
        for cand in candidates:
            if last_sig != (beat.location_id, cand):
                return cand
        return candidates[0]

    def _choose_motion(self, beat: NarrativeBeat, shot_type: ShotType, camera_notes: str) -> CameraMotion:
        notes_low = camera_notes.lower()
        # Honor static hold explicitly for high-tension reaction / atmosphere beats or brief guidance
        if "static" in notes_low or "sabit" in notes_low:
            return "static"
        if beat.silent and beat.beat_kind in ("reaction", "atmosphere") and beat.emotion_intensity >= 0.7:
            return "static"
        if shot_type == "tracking" or beat.beat_kind == "silent_action":
            return "track"
        if shot_type in ("establishing", "wide") and beat.importance >= 0.6:
            return "push_in"
        if shot_type in ("closeup", "extreme_closeup", "insert"):
            return "push_in" if beat.emotion_intensity >= 0.55 else "static"
        if beat.emotion_intensity < 0.35:
            return "static"
        return "drift"

    def _choose_transition(
        self,
        prev_beat: NarrativeBeat | None,
        beat: NarrativeBeat,
    ) -> TransitionSpec:
        if prev_beat is None:
            return TransitionSpec("cut", 0.0, "episode_open")
        if prev_beat.location_id != beat.location_id:
            return TransitionSpec("crossfade", 0.28, "location_change")
        if beat.has_impact:
            return TransitionSpec("cut", 0.0, "impact_accent")
        return TransitionSpec("cut", 0.0, "same_location_continuity")

    def plan_episode(
        self,
        *,
        brief: EpisodeBrief,
        beats: list[NarrativeBeat],
        initial_state: WorldState,
        final_state: WorldState | None = None,
    ) -> DirectorPlan:
        """Build a DirectorPlan from user beats without inventing or removing story events."""
        allow_silent = True
        avoid_tokens: set[str] = set()
        camera_notes = ""
        if brief.creative_brief is not None:
            allow_silent = brief.creative_brief.allow_silent_beats
            avoid_tokens = {a.strip().lower() for a in brief.creative_brief.avoid if a.strip()}
            camera_notes = brief.creative_brief.camera_notes

        shots: list[ShotPlan] = []
        camera_specs: dict[str, CameraSpec] = {}
        transitions: dict[str, TransitionSpec] = {}
        prev_sigs: list[tuple[str, ShotType]] = []
        preserved_ids: list[str] = []
        unverified_notes: list[str] = []

        cursor_s = 0.0
        prev_beat: NarrativeBeat | None = None

        for idx, beat in enumerate(beats):
            if beat.silent and not allow_silent:
                unverified_notes.append(
                    f"Beat '{beat.beat_id}' is marked silent, while creative_brief.allow_silent_beats=False "
                    "(kept intact to preserve user story events; review manually)."
                )
            preserved_ids.append(beat.beat_id)

            shot_id = f"ep{brief.episode:02d}_{beat.beat_id}"
            dur = self._compute_duration(beat)
            start_s = round(cursor_s, 3)
            end_s = round(cursor_s + dur, 3)
            cursor_s = end_s

            shot_type = self._choose_shot_type(beat, idx, prev_sigs, avoid_tokens)
            motion = self._choose_motion(beat, shot_type, camera_notes)
            rack = (
                RackFocus(start_distance_m=5.5, end_distance_m=1.8, blur_strength=0.55)
                if shot_type in ("insert", "ots") and beat.emotion_intensity >= 0.65
                else None
            )
            shake = (
                ImpulseShake(start_u=0.05, duration_u=0.22, amplitude_px=10.0)
                if beat.has_impact
                else None
            )

            cam = build_shot_camera(
                shot_type,
                motion=motion,
                intensity=beat.emotion_intensity,
                focus_subject=beat.focus_character,
                rack_focus=rack,
                shake=shake,
                rationale=f"beat_kind={beat.beat_kind}, importance={beat.importance}, pacing={self.style.pacing}",
            )
            tr = self._choose_transition(prev_beat, beat)

            # Respect WorldState door labels automatically when a door is visible
            resolved_doors = {
                d_id: initial_state.door_labels.get(d_id, shown)
                for d_id, shown in beat.visible_doors.items()
            }

            shots.append(
                ShotPlan(
                    shot_id=shot_id,
                    start_s=start_s,
                    end_s=end_s,
                    location_id=beat.location_id,
                    shot_type=shot_type,
                    beat_kind=beat.beat_kind,
                    characters_present=list(beat.characters),
                    visible_doors=resolved_doors,
                    visible_objects=list(beat.visible_objects),
                    events=list(beat.events),
                    silent_beat=beat.silent,
                    notes=beat.notes,
                )
            )
            camera_specs[shot_id] = cam
            transitions[shot_id] = tr
            prev_sigs.append((beat.location_id, shot_type))
            prev_beat = beat

        scene_plan = ScenePlan(
            series_id=brief.series_id,
            episode=brief.episode,
            shots=shots,
            initial_state=initial_state,
            final_state=final_state or initial_state,
        )
        return DirectorPlan(
            scene_plan=scene_plan,
            camera_specs=camera_specs,
            transitions=transitions,
            preserved_beat_ids=preserved_ids,
            unverified_notes=unverified_notes,
        )
