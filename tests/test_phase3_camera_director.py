"""Phase 3 tests: parameterized camera library, pacing, Director beat planning, and ContinuityValidator integration."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from engine.camera import (
    ALL_SHOT_TYPES,
    ImpulseShake,
    RackFocus,
    build_shot_camera,
    sample_camera,
)
from engine.continuity import ContinuityValidator
from engine.director import DirectorialEngine, NarrativeBeat
from engine.schema import (
    CharacterSheet,
    CreativeBrief,
    EpisodeBrief,
    LocationSheet,
    ProjectSettings,
    StyleProfile,
    WorldState,
)
from engine.schema.types import CharacterRuntimeState

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_fixture():
    raw = json.loads((REPO_ROOT / "projects" / "bir-kat-yukari" / "series_fixture.json").read_text(encoding="utf-8"))
    project = ProjectSettings.from_dict(raw["project"])
    style = StyleProfile.from_dict(raw["style"])
    characters = {k: CharacterSheet.from_dict(v) for k, v in raw["characters"].items()}
    locations = {k: LocationSheet.from_dict(v) for k, v in raw["locations"].items()}
    return project, style, characters, locations


class TestPhase3CameraAndDirector(unittest.TestCase):
    def setUp(self) -> None:
        self.project, self.style, self.characters, self.locations = _load_fixture()
        self.init_state = WorldState(
            series_id="bir-kat-yukari",
            episode=1,
            story_time_label="23.12.2026 02:13",
            story_day_index=0,
            characters={
                "hero": CharacterRuntimeState("hero", "hallway", "jacket_teal", "standing", "front")
            },
            door_labels={"apt_hero": "6B"},
        )

    def test_all_11_shot_types_supported_and_parameterized(self) -> None:
        self.assertEqual(len(ALL_SHOT_TYPES), 11)
        for st in ALL_SHOT_TYPES:
            spec = build_shot_camera(st, motion="static", zoom_override=None, rationale="test")
            s0 = sample_camera(spec, 0.0)
            s1 = sample_camera(spec, 1.0)
            self.assertEqual(s0.zoom, s1.zoom)
            self.assertEqual(s0.pan_x, s1.pan_x)
            # Verify parameter override works
            spec_ov = build_shot_camera(st, zoom_override=1.42, tilt_override=-9.0, dof_override=0.33)
            self.assertAlmostEqual(spec_ov.zoom_start, 1.42)
            self.assertAlmostEqual(spec_ov.tilt_deg, -9.0)
            self.assertAlmostEqual(spec_ov.dof_blur, 0.33)

    def test_camera_motion_rack_focus_and_decaying_shake(self) -> None:
        rf = RackFocus(start_distance_m=6.0, end_distance_m=1.5, start_u=0.2, end_u=0.8)
        sh = ImpulseShake(start_u=0.0, duration_u=0.3, amplitude_px=14.0, frequency_hz=20.0)
        spec = build_shot_camera("medium", motion="push_in", intensity=0.8, rack_focus=rf, shake=sh)
        s0 = sample_camera(spec, 0.0, shot_duration_s=3.0)
        s_mid = sample_camera(spec, 0.5, shot_duration_s=3.0)
        s1 = sample_camera(spec, 1.0, shot_duration_s=3.0)
        self.assertGreater(s1.zoom, s0.zoom)
        self.assertLess(s_mid.focus_distance_m, s0.focus_distance_m)
        self.assertAlmostEqual(s1.focus_distance_m, 1.5, places=2)
        self.assertNotEqual(s0.shake_x, 0.0)
        self.assertEqual(s1.shake_x, 0.0)

    def test_director_preserves_user_beats_and_supports_all_beat_kinds(self) -> None:
        director = DirectorialEngine(
            characters=self.characters,
            locations=self.locations,
            style=self.style,
            project=self.project,
        )
        beats = [
            NarrativeBeat("b1", "apartment_exterior", 3.0, "atmosphere", silent=True, importance=0.8),
            NarrativeBeat("b2", "hallway", 3.5, "direct", ["hero"], visible_doors={"apt_hero": "6B"}),
            NarrativeBeat("b3", "hallway", 2.2, "reaction", ["hero"], focus_character="hero", emotion_intensity=0.85, silent=True),
            NarrativeBeat("b4", "hallway", 2.5, "silent_action", ["hero"], silent=True, emotion_intensity=0.6),
            NarrativeBeat("b5", "living_room", 3.0, "symbolic", ["hero"], focus_character="hero", emotion_intensity=0.75, has_impact=True),
        ]
        brief = EpisodeBrief("bir-kat-yukari", 1, "voice.wav")
        dp = director.plan_episode(brief=brief, beats=beats, initial_state=self.init_state)

        # Does not invent or remove beats
        self.assertEqual(dp.preserved_beat_ids, [b.beat_id for b in beats])
        self.assertEqual(len(dp.scene_plan.shots), len(beats))

        # High-tension silent reaction uses intentionally static camera
        self.assertEqual(dp.camera_specs["ep01_b3"].motion, "static")
        # Silent action uses tracking motion
        self.assertEqual(dp.camera_specs["ep01_b4"].motion, "track")
        # Location change produces crossfade transition
        self.assertEqual(dp.transitions["ep01_b2"].kind, "crossfade")
        # Impact beat gets decaying shake
        self.assertIsNotNone(dp.camera_specs["ep01_b5"].shake)

        # Passes Phase 1 ContinuityValidator cleanly!
        validator = ContinuityValidator(
            characters=self.characters,
            locations=self.locations,
            style=self.style,
            project=self.project,
        )
        report = validator.validate_episode(brief=brief, scene_plan=dp.scene_plan)
        self.assertTrue(report.ok, msg=f"Unexpected continuity errors: {report.errors}")

    def test_director_avoids_repeated_framing_in_same_location(self) -> None:
        director = DirectorialEngine(
            characters=self.characters,
            locations=self.locations,
            style=self.style,
            project=self.project,
        )
        beats = [
            NarrativeBeat(f"s{i}", "elevator", 2.0, "direct", ["hero"])
            for i in range(4)
        ]
        dp = director.plan_episode(
            brief=EpisodeBrief("bir-kat-yukari", 1, "voice.wav"),
            beats=beats,
            initial_state=self.init_state,
        )
        types = [s.shot_type for s in dp.scene_plan.shots]
        for a, b in zip(types, types[1:]):
            self.assertNotEqual(a, b, msg=f"Back-to-back repeated shot type: {types}")

    def test_pacing_varies_by_style_profile(self) -> None:
        beat = [NarrativeBeat("b1", "hallway", 3.0, "atmosphere", silent=True, importance=0.7)]
        brief = EpisodeBrief("bir-kat-yukari", 1, "voice.wav")

        slow_style = StyleProfile.from_dict({**self.style.to_dict(), "pacing": "slow"})
        fast_style = StyleProfile.from_dict({**self.style.to_dict(), "pacing": "energetic"})

        slow_plan = DirectorialEngine(
            characters=self.characters, locations=self.locations, style=slow_style, project=self.project
        ).plan_episode(brief=brief, beats=beat, initial_state=self.init_state)
        fast_plan = DirectorialEngine(
            characters=self.characters, locations=self.locations, style=fast_style, project=self.project
        ).plan_episode(brief=brief, beats=beat, initial_state=self.init_state)

        slow_dur = slow_plan.scene_plan.shots[0].end_s
        fast_dur = fast_plan.scene_plan.shots[0].end_s
        self.assertGreater(slow_dur, fast_dur)

    def test_creative_brief_avoid_filters_shot_type_and_respects_static_note(self) -> None:
        director = DirectorialEngine(
            characters=self.characters,
            locations=self.locations,
            style=self.style,
            project=self.project,
        )
        beats = [NarrativeBeat("b1", "hallway", 2.5, "reaction", ["hero"], emotion_intensity=0.8)]
        brief = EpisodeBrief(
            "bir-kat-yukari",
            1,
            "voice.wav",
            creative_brief=CreativeBrief(avoid=["closeup"], camera_notes="sabit kamera"),
        )
        dp = director.plan_episode(brief=brief, beats=beats, initial_state=self.init_state)
        self.assertNotEqual(dp.scene_plan.shots[0].shot_type, "closeup")
        self.assertEqual(dp.camera_specs["ep01_b1"].motion, "static")


if __name__ == "__main__":
    unittest.main()
