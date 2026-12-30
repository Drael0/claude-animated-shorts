"""Automated continuity, identity, brief, and rule validator.

Important: items that cannot be verified deterministically from structured
data (such as subtle visual-narrative feel, emotional pacing, or final rendered
pixel aesthetics) are explicitly emitted in ``ValidationReport.unverified_checks``
rather than being marked as passed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from engine.schema.types import (
    CharacterSheet,
    EpisodeBrief,
    LocationSheet,
    ProjectSettings,
    ScenePlan,
    StyleProfile,
    WorldState,
    resolve_captions_enabled,
)

DEFAULT_UNVERIFIED_CHECKS: tuple[str, ...] = (
    "visual_narrative_nuance: subtle storytelling subtext requires human/visual review",
    "emotional_pacing_feel: rhythmic tension and comedic timing require playback review",
    "rendered_pixel_aesthetics: lighting mood, framing balance, and final shader output require rendered frame inspection",
    "spoken_word_lip_sync_quality: audio-to-mouth naturalness requires listening + playback review",
)


@dataclass
class ValidationIssue:
    severity: Literal["error", "warning"]
    code: str
    message: str
    shot_id: str | None = None
    field_name: str | None = None


@dataclass
class ValidationReport:
    series_id: str
    episode: int
    issues: list[ValidationIssue] = field(default_factory=list)
    unverified_checks: list[str] = field(default_factory=lambda: list(DEFAULT_UNVERIFIED_CHECKS))
    resolved_captions_enabled: bool | None = None

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "series_id": self.series_id,
            "episode": self.episode,
            "ok": self.ok,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "resolved_captions_enabled": self.resolved_captions_enabled,
            "issues": [asdict(i) for i in self.issues],
            "unverified_checks": list(self.unverified_checks),
        }


def _collect_event_types(scene_plan: ScenePlan) -> dict[str, list[dict[str, Any]]]:
    events_by_type: dict[str, list[dict[str, Any]]] = {}
    for shot in scene_plan.shots:
        for ev in shot.events:
            events_by_type.setdefault(ev.event_type, []).append(
                {"shot_id": shot.shot_id, "actor_id": ev.actor_id, "target_id": ev.target_id, "detail": ev.detail}
            )
    return events_by_type


class ContinuityValidator:
    """Validates character identity, locations/doors, objects, outfits, briefs, and transitions."""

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

    def validate_episode(
        self,
        *,
        brief: EpisodeBrief,
        scene_plan: ScenePlan,
        prev_state: WorldState | None = None,
    ) -> ValidationReport:
        report = ValidationReport(
            series_id=brief.series_id,
            episode=brief.episode,
            resolved_captions_enabled=resolve_captions_enabled(self.style, self.project, brief),
        )

        # 1. Mandatory voiceover + single-narrator rule
        if not brief.narrator_voice_path or not brief.narrator_voice_path.strip():
            report.issues.append(
                ValidationIssue(
                    severity="error",
                    code="MISSING_NARRATOR_VOICE",
                    message="EpisodeBrief.narrator_voice_path is mandatory and cannot be empty.",
                    field_name="narrator_voice_path",
                )
            )
        if self.project.single_narrator_only and brief.extra_tts_voices:
            report.issues.append(
                ValidationIssue(
                    severity="error",
                    code="MULTIPLE_NARRATOR_VOICES_DISALLOWED",
                    message=(
                        "Single-narrator rule violated: extra_tts_voices must be empty "
                        f"(got {brief.extra_tts_voices})."
                    ),
                    field_name="extra_tts_voices",
                )
            )

        # 2. Creative brief internal conflicts & state conflicts
        if brief.creative_brief is not None:
            must_norm = {m.strip().lower(): m for m in brief.creative_brief.must_show if m.strip()}
            avoid_norm = {a.strip().lower(): a for a in brief.creative_brief.avoid if a.strip()}
            for key in sorted(must_norm.keys() & avoid_norm.keys()):
                report.issues.append(
                    ValidationIssue(
                        severity="error",
                        code="BRIEF_SELF_CONFLICT",
                        message=(
                            f"CreativeBrief contradicts itself: '{must_norm[key]}' appears in "
                            "both must_show and avoid."
                        ),
                        field_name="creative_brief",
                    )
                )
            state_for_brief = prev_state or scene_plan.initial_state
            if state_for_brief is not None:
                for obj in state_for_brief.objects.values():
                    if obj.status in ("lost", "destroyed"):
                        for mk, raw_m in must_norm.items():
                            if obj.object_id.lower() in mk or obj.label.lower() in mk:
                                report.issues.append(
                                    ValidationIssue(
                                        severity="error",
                                        code="BRIEF_OBJECT_STATE_CONFLICT",
                                        message=(
                                            f"CreativeBrief must_show references '{raw_m}', "
                                            f"but object '{obj.object_id}' is marked '{obj.status}'."
                                        ),
                                        field_name="creative_brief.must_show",
                                    )
                                )

        # 3. CharacterSheet integrity
        for cid, sheet in self.characters.items():
            if not sheet.skin_color or not sheet.hair_color:
                report.issues.append(
                    ValidationIssue(
                        severity="error",
                        code="INCOMPLETE_CHARACTER_SHEET",
                        message=f"Character '{cid}' is missing required skin_color or hair_color.",
                        field_name="characters",
                    )
                )
            if sheet.default_outfit_id not in sheet.outfits:
                report.issues.append(
                    ValidationIssue(
                        severity="error",
                        code="INVALID_DEFAULT_OUTFIT",
                        message=(
                            f"Character '{cid}' default_outfit_id '{sheet.default_outfit_id}' "
                            "does not exist in outfits."
                        ),
                        field_name="default_outfit_id",
                    )
                )

        # 4. Cross-episode continuity (prev_state -> scene_plan.initial_state)
        if prev_state is not None and scene_plan.initial_state is not None:
            self._check_state_pair(
                report=report,
                before=prev_state,
                after=scene_plan.initial_state,
                events_by_type={},
                is_cross_episode=True,
            )

        # 5. Intra-episode shot validation
        events_by_type = _collect_event_types(scene_plan)
        prev_sig: tuple[str, str] | None = None
        repeat_run = 0
        for shot in scene_plan.shots:
            if shot.end_s <= shot.start_s:
                report.issues.append(
                    ValidationIssue(
                        severity="error",
                        code="INVALID_SHOT_DURATION",
                        message=f"Shot '{shot.shot_id}' has end_s ({shot.end_s}) <= start_s ({shot.start_s}).",
                        shot_id=shot.shot_id,
                    )
                )
            loc = self.locations.get(shot.location_id)
            if loc is None:
                report.issues.append(
                    ValidationIssue(
                        severity="error",
                        code="UNKNOWN_LOCATION",
                        message=f"Shot '{shot.shot_id}' references unknown location '{shot.location_id}'.",
                        shot_id=shot.shot_id,
                    )
                )
            else:
                for door_id, shown_label in shot.visible_doors.items():
                    expected = loc.door_numbers.get(door_id)
                    if expected is not None and shown_label != expected:
                        report.issues.append(
                            ValidationIssue(
                                severity="error",
                                code="DOOR_NUMBER_MISMATCH",
                                message=(
                                    f"Shot '{shot.shot_id}' shows door '{door_id}' as '{shown_label}', "
                                    f"expected '{expected}' from LocationSheet '{loc.location_id}'."
                                ),
                                shot_id=shot.shot_id,
                                field_name="visible_doors",
                            )
                        )
            for cid in shot.characters_present:
                sheet = self.characters.get(cid)
                if sheet is None:
                    report.issues.append(
                        ValidationIssue(
                            severity="error",
                            code="UNKNOWN_CHARACTER",
                            message=f"Shot '{shot.shot_id}' references unknown character '{cid}'.",
                            shot_id=shot.shot_id,
                        )
                    )
                    continue
                override_outfit = shot.outfit_overrides.get(cid)
                if override_outfit is not None and override_outfit not in sheet.outfits:
                    report.issues.append(
                        ValidationIssue(
                            severity="error",
                            code="UNKNOWN_OUTFIT",
                            message=(
                                f"Shot '{shot.shot_id}' assigns unknown outfit '{override_outfit}' "
                                f"to character '{cid}'."
                            ),
                            shot_id=shot.shot_id,
                        )
                    )

            # Warn on 3+ consecutive identical (location, shot_type) pairs
            sig = (shot.location_id, shot.shot_type)
            if sig == prev_sig:
                repeat_run += 1
                if repeat_run >= 3:
                    report.issues.append(
                        ValidationIssue(
                            severity="warning",
                            code="REPEATED_SHOT_FRAMING",
                            message=(
                                f"Shot '{shot.shot_id}' repeats ({shot.location_id}, {shot.shot_type}) "
                                f"{repeat_run} times consecutively."
                            ),
                            shot_id=shot.shot_id,
                        )
                    )
            else:
                prev_sig = sig
                repeat_run = 1

        # 6. Initial -> Final state transition checks within the episode
        if scene_plan.initial_state is not None and scene_plan.final_state is not None:
            self._check_state_pair(
                report=report,
                before=scene_plan.initial_state,
                after=scene_plan.final_state,
                events_by_type=events_by_type,
                is_cross_episode=False,
            )

        # 7. Held-object consistency on final_state
        if scene_plan.final_state is not None:
            self._check_held_object_consistency(report, scene_plan.final_state)

        return report

    def _check_state_pair(
        self,
        *,
        report: ValidationReport,
        before: WorldState,
        after: WorldState,
        events_by_type: dict[str, list[dict[str, Any]]],
        is_cross_episode: bool,
    ) -> None:
        prefix = "CROSS_EP_" if is_cross_episode else ""

        # Time progression check
        if after.story_day_index < before.story_day_index:
            report.issues.append(
                ValidationIssue(
                    severity="error",
                    code=f"{prefix}TIME_REGRESSION",
                    message=(
                        f"story_day_index regressed from {before.story_day_index} "
                        f"to {after.story_day_index}."
                    ),
                )
            )

        # Door label consistency
        for door_id, old_label in before.door_labels.items():
            new_label = after.door_labels.get(door_id)
            if new_label is not None and new_label != old_label:
                report.issues.append(
                    ValidationIssue(
                        severity="error",
                        code=f"{prefix}DOOR_LABEL_DRIFT",
                        message=f"Door '{door_id}' changed label from '{old_label}' to '{new_label}'.",
                        field_name="door_labels",
                    )
                )

        # Object persistence check
        justified_obj_events = (
            events_by_type.get("object_drop", [])
            + events_by_type.get("object_transfer", [])
            + events_by_type.get("object_store", [])
            + events_by_type.get("object_lose", [])
            + events_by_type.get("object_destroy", [])
        )
        justified_targets = {e["target_id"] for e in justified_obj_events if e.get("target_id")}

        for oid, old_obj in before.objects.items():
            if old_obj.status in ("lost", "destroyed"):
                new_obj = after.objects.get(oid)
                if new_obj is not None and new_obj.status in ("present", "held"):
                    report.issues.append(
                        ValidationIssue(
                            severity="error",
                            code=f"{prefix}OBJECT_RESURRECTED",
                            message=(
                                f"Object '{oid}' was '{old_obj.status}' but reappeared as '{new_obj.status}'."
                            ),
                            field_name="objects",
                        )
                    )
                continue

            if oid not in after.objects:
                if oid not in justified_targets:
                    report.issues.append(
                        ValidationIssue(
                            severity="error",
                            code=f"{prefix}OBJECT_VANISHED",
                            message=(
                                f"Object '{oid}' disappeared between states without an explicit "
                                "object_drop/transfer/store/lose/destroy event."
                            ),
                            field_name="objects",
                        )
                    )
            elif after.objects[oid].status in ("lost", "destroyed") and oid not in justified_targets:
                report.issues.append(
                    ValidationIssue(
                        severity="error",
                        code=f"{prefix}OBJECT_UNEXPLAINED_LOSS",
                        message=(
                            f"Object '{oid}' changed from '{old_obj.status}' to "
                            f"'{after.objects[oid].status}' without an explicit event."
                        ),
                        field_name="objects",
                    )
                )

        # Character outfit continuity
        outfit_changes = {e["actor_id"] for e in events_by_type.get("outfit_change", []) if e.get("actor_id")}
        for cid, old_c in before.characters.items():
            new_c = after.characters.get(cid)
            if new_c is None:
                continue
            if new_c.outfit_id != old_c.outfit_id and cid not in outfit_changes:
                report.issues.append(
                    ValidationIssue(
                        severity="error",
                        code=f"{prefix}UNEXPLAINED_OUTFIT_CHANGE",
                        message=(
                            f"Character '{cid}' changed outfit from '{old_c.outfit_id}' to "
                            f"'{new_c.outfit_id}' without an outfit_change event."
                        ),
                        field_name="characters.outfit_id",
                    )
                )

    def _check_held_object_consistency(self, report: ValidationReport, state: WorldState) -> None:
        for cid, cstate in state.characters.items():
            for oid in cstate.held_objects:
                obj = state.objects.get(oid)
                if obj is None:
                    report.issues.append(
                        ValidationIssue(
                            severity="error",
                            code="MISSING_HELD_OBJECT",
                            message=f"Character '{cid}' holds '{oid}', which is missing from WorldState.objects.",
                            field_name="held_objects",
                        )
                    )
                elif obj.status != "held" or obj.holder_character_id != cid:
                    report.issues.append(
                        ValidationIssue(
                            severity="error",
                            code="HELD_OBJECT_MISMATCH",
                            message=(
                                f"Character '{cid}' lists '{oid}' as held, but object state is "
                                f"(status={obj.status}, holder={obj.holder_character_id})."
                            ),
                            field_name="held_objects",
                        )
                    )
