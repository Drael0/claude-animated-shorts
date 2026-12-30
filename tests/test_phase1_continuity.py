"""Phase 1 unit, negative (deliberate fault), and regression tests.

Run with:
    python3 -B -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from engine.continuity import ContinuityStore, ContinuityValidator
from engine.schema import (
    CharacterSheet,
    CreativeBrief,
    EpisodeBrief,
    LocationSheet,
    ObjectState,
    ProjectSettings,
    SceneEvent,
    ScenePlan,
    ShotPlan,
    StyleProfile,
    WorldState,
    resolve_captions_enabled,
)
from engine.schema.types import CharacterRuntimeState

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO_ROOT / "projects" / "bir-kat-yukari" / "series_fixture.json"


def _load_fixture():
    raw = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    project = ProjectSettings.from_dict(raw["project"])
    style = StyleProfile.from_dict(raw["style"])
    characters = {k: CharacterSheet.from_dict(v) for k, v in raw["characters"].items()}
    locations = {k: LocationSheet.from_dict(v) for k, v in raw["locations"].items()}
    return project, style, characters, locations


def _ep1_valid_plan() -> ScenePlan:
    init_state = WorldState(
        series_id="bir-kat-yukari",
        episode=1,
        story_time_label="23.12.2026 02:13",
        story_day_index=0,
        characters={
            "hero": CharacterRuntimeState(
                character_id="hero",
                location_id="apartment_exterior",
                outfit_id="jacket_teal",
                pose="standing",
                angle="front",
                held_objects=["phone"],
            )
        },
        objects={
            "phone": ObjectState(
                object_id="phone",
                label="Telefon",
                status="held",
                holder_character_id="hero",
            )
        },
        doors={"apt_hero": "closed"},
        door_labels={"apt_hero": "6B"},
        clues=[],
    )
    final_state = WorldState(
        series_id="bir-kat-yukari",
        episode=2,  # will be overwritten per episode below if needed
        story_time_label="23.12.2026 08:30",
        story_day_index=0,
        characters={
            "hero": CharacterRuntimeState(
                character_id="hero",
                location_id="bedroom",
                outfit_id="morning_tank",
                pose="sitting",
                angle="front",
                held_objects=["phone"],
                knowledge=["elevator_stopped_at_7", "saw_twin", "photo_taken_from_inside"],
            )
        },
        objects={
            "phone": ObjectState(
                object_id="phone",
                label="Telefon",
                status="held",
                holder_character_id="hero",
                metadata={"last_photo_time": "02:13"},
            )
        },
        doors={"apt_hero": "closed"},
        door_labels={"apt_hero": "6B"},
        clues=["photo_02_13_from_inside"],
    )
    final_state.episode = 1
    shots = [
        ShotPlan("ep1_s1", 0.0, 2.5, "apartment_exterior", "establishing", "direct", []),
        ShotPlan("ep1_s2", 2.5, 19.1, "elevator", "medium", "direct", ["hero"]),
        ShotPlan("ep1_s3", 19.1, 29.0, "elevator", "closeup", "direct", ["hero"], visible_objects=["phone"]),
        ShotPlan(
            "ep1_s4", 29.0, 42.3, "hallway", "wide", "direct", ["hero"],
            visible_doors={"apt_hero": "6B"},
        ),
        ShotPlan(
            "ep1_s5", 42.3, 48.4, "hallway", "low_angle", "direct", ["hero"],
            visible_doors={"apt_hero": "6B"},
        ),
        ShotPlan("ep1_s6", 48.4, 54.0, "hallway", "closeup", "reaction", ["hero"]),
        ShotPlan("ep1_s7", 54.0, 68.4, "living_room", "ots", "direct", ["hero"]),
        ShotPlan("ep1_s8", 68.4, 71.75, "hallway", "wide", "direct", ["hero"]),
        ShotPlan(
            "ep1_s9", 71.75, 90.12, "bedroom", "medium", "direct", ["hero"],
            outfit_overrides={"hero": "morning_tank"},
            visible_objects=["phone"],
            events=[SceneEvent("outfit_change", 71.75, actor_id="hero", detail={"to": "morning_tank"})],
        ),
    ]
    return ScenePlan("bir-kat-yukari", 1, shots, init_state, final_state)


def _ep2_valid_plan(prev_state: WorldState) -> ScenePlan:
    ep2_init = WorldState.from_dict(prev_state.to_dict())
    ep2_init.episode = 2
    ep2_final = WorldState.from_dict(ep2_init.to_dict())
    ep2_final.story_time_label = "23.12.2026 20:15"
    ep2_final.characters["hero"].location_id = "stairwell"
    ep2_final.characters["hero"].outfit_id = "jacket_teal"
    ep2_final.clues.append("photo_dated_24_12_2026")
    ep2_final.objects["old_frame"] = ObjectState(
        object_id="old_frame",
        label="Eski Çerçeve",
        status="held",
        holder_character_id="hero",
    )
    ep2_final.characters["hero"].held_objects.append("old_frame")

    shots = [
        ShotPlan("ep2_s1", 0.0, 8.2, "bedroom", "medium", "direct", ["hero"], visible_objects=["phone"]),
        ShotPlan("ep2_s2", 8.2, 25.25, "bedroom", "insert", "symbolic", [], visible_objects=["phone"]),
        ShotPlan(
            "ep2_s3", 25.25, 39.8, "lobby", "medium", "direct", ["hero", "caretaker"],
            outfit_overrides={"hero": "jacket_teal"},
            events=[SceneEvent("outfit_change", 25.25, actor_id="hero", detail={"to": "jacket_teal"})],
        ),
        ShotPlan("ep2_s4", 39.8, 52.6, "elevator", "wide", "symbolic", []),
        ShotPlan("ep2_s5", 52.6, 64.5, "stairwell", "medium", "direct", ["hero"], visible_objects=["old_frame"]),
        ShotPlan("ep2_s6", 64.5, 72.3, "stairwell", "closeup", "direct", [], visible_objects=["old_frame"]),
        ShotPlan("ep2_s7", 72.3, 77.9, "stairwell", "insert", "direct", [], visible_objects=["phone"]),
        ShotPlan("ep2_s8", 77.9, 85.32, "elevator", "insert", "direct", ["hero"], visible_objects=["phone"]),
    ]
    return ScenePlan("bir-kat-yukari", 2, shots, ep2_init, ep2_final)


class TestPhase1SchemaAndContinuity(unittest.TestCase):
    def setUp(self) -> None:
        self.project, self.style, self.characters, self.locations = _load_fixture()
        self.validator = ContinuityValidator(
            characters=self.characters,
            locations=self.locations,
            style=self.style,
            project=self.project,
        )

    def test_valid_bir_kat_yukari_ep1_and_ep2_chain_with_store(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ContinuityStore(tmp)
            ep1_brief = EpisodeBrief(
                series_id="bir-kat-yukari",
                episode=1,
                narrator_voice_path="ses-proje/voice/voice.wav",
            )
            ep1_plan = _ep1_valid_plan()
            r1 = self.validator.validate_episode(brief=ep1_brief, scene_plan=ep1_plan)
            self.assertTrue(r1.ok, msg=f"Unexpected ep1 errors: {r1.errors}")
            self.assertGreater(len(r1.unverified_checks), 0)

            assert ep1_plan.final_state is not None
            saved_path = store.save_state(ep1_plan.final_state)
            self.assertTrue(saved_path.exists())
            loaded_prev = store.load_latest("bir-kat-yukari")
            self.assertIsNotNone(loaded_prev)

            ep2_brief = EpisodeBrief(
                series_id="bir-kat-yukari",
                episode=2,
                narrator_voice_path="ses-proje-2/voice/voice.wav",
                creative_brief=CreativeBrief(
                    desired_feeling="artan gerilim",
                    must_show=["cam yansımasındaki gölge", "eski çerçeve arkası not"],
                    avoid=["hızlı komedi kesmeleri"],
                    allow_silent_beats=True,
                ),
            )
            ep2_plan = _ep2_valid_plan(loaded_prev)
            r2 = self.validator.validate_episode(
                brief=ep2_brief, scene_plan=ep2_plan, prev_state=loaded_prev
            )
            self.assertTrue(r2.ok, msg=f"Unexpected ep2 errors: {r2.errors}")

    def test_store_refuses_silent_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ContinuityStore(tmp)
            plan = _ep1_valid_plan()
            assert plan.final_state is not None
            store.save_state(plan.final_state)
            with self.assertRaises(FileExistsError):
                store.save_state(plan.final_state)
            # Explicit override succeeds
            store.save_state(plan.final_state, allow_overwrite=True)

    def test_captions_precedence(self) -> None:
        # Style default is False
        b_default = EpisodeBrief("bir-kat-yukari", 1, "voice.wav")
        self.assertFalse(resolve_captions_enabled(self.style, self.project, b_default))

        # Project override True beats Style default False
        proj_on = ProjectSettings.from_dict({**self.project.to_dict(), "captions_enabled_override": True})
        self.assertTrue(resolve_captions_enabled(self.style, proj_on, b_default))

        # Episode override False beats Project override True
        b_off = EpisodeBrief("bir-kat-yukari", 1, "voice.wav", captions_enabled_override=False)
        self.assertFalse(resolve_captions_enabled(self.style, proj_on, b_off))

    def test_negative_wrong_door_number_caught(self) -> None:
        plan = _ep1_valid_plan()
        plan.shots[3].visible_doors = {"apt_hero": "7B"}  # deliberate bug!
        brief = EpisodeBrief("bir-kat-yukari", 1, "voice.wav")
        report = self.validator.validate_episode(brief=brief, scene_plan=plan)
        codes = {i.code for i in report.errors}
        self.assertFalse(report.ok)
        self.assertIn("DOOR_NUMBER_MISMATCH", codes)

    def test_negative_vanished_object_caught(self) -> None:
        plan = _ep1_valid_plan()
        assert plan.final_state is not None
        del plan.final_state.objects["phone"]  # deliberate bug: phone vanished!
        plan.final_state.characters["hero"].held_objects.clear()
        brief = EpisodeBrief("bir-kat-yukari", 1, "voice.wav")
        report = self.validator.validate_episode(brief=brief, scene_plan=plan)
        codes = {i.code for i in report.errors}
        self.assertIn("OBJECT_VANISHED", codes)

    def test_negative_unexplained_outfit_change_caught(self) -> None:
        plan = _ep1_valid_plan()
        # remove outfit_change event while final_state changes jacket_teal -> morning_tank
        plan.shots[-1].events = []
        brief = EpisodeBrief("bir-kat-yukari", 1, "voice.wav")
        report = self.validator.validate_episode(brief=brief, scene_plan=plan)
        codes = {i.code for i in report.errors}
        self.assertIn("UNEXPLAINED_OUTFIT_CHANGE", codes)

    def test_negative_brief_self_and_state_conflicts_caught(self) -> None:
        plan = _ep1_valid_plan()
        assert plan.initial_state is not None
        plan.initial_state.objects["old_key"] = ObjectState("old_key", "Eski Anahtar", status="lost")
        brief = EpisodeBrief(
            series_id="bir-kat-yukari",
            episode=1,
            narrator_voice_path="voice.wav",
            creative_brief=CreativeBrief(
                must_show=["eski anahtar", "loş ışık"],
                avoid=["loş ışık"],
            ),
        )
        report = self.validator.validate_episode(brief=brief, scene_plan=plan)
        codes = {i.code for i in report.errors}
        self.assertIn("BRIEF_SELF_CONFLICT", codes)
        self.assertIn("BRIEF_OBJECT_STATE_CONFLICT", codes)

    def test_negative_multiple_tts_voices_rejected(self) -> None:
        plan = _ep1_valid_plan()
        brief = EpisodeBrief(
            series_id="bir-kat-yukari",
            episode=1,
            narrator_voice_path="voice.wav",
            extra_tts_voices=["caretaker_tts.wav"],
        )
        report = self.validator.validate_episode(brief=brief, scene_plan=plan)
        codes = {i.code for i in report.errors}
        self.assertIn("MULTIPLE_NARRATOR_VOICES_DISALLOWED", codes)

    def test_negative_missing_mandatory_voice_rejected(self) -> None:
        plan = _ep1_valid_plan()
        brief = EpisodeBrief("bir-kat-yukari", 1, "")
        report = self.validator.validate_episode(brief=brief, scene_plan=plan)
        codes = {i.code for i in report.errors}
        self.assertIn("MISSING_NARRATOR_VOICE", codes)

    def test_negative_cross_episode_time_and_door_drift_caught(self) -> None:
        ep1 = _ep1_valid_plan()
        assert ep1.final_state is not None
        ep1.final_state.story_day_index = 2
        ep2 = _ep2_valid_plan(ep1.final_state)
        assert ep2.initial_state is not None
        ep2.initial_state.story_day_index = 1  # time regression!
        ep2.initial_state.door_labels["apt_hero"] = "7B"  # drift!
        brief = EpisodeBrief("bir-kat-yukari", 2, "voice2.wav")
        report = self.validator.validate_episode(brief=brief, scene_plan=ep2, prev_state=ep1.final_state)
        codes = {i.code for i in report.errors}
        self.assertIn("CROSS_EP_TIME_REGRESSION", codes)
        self.assertIn("CROSS_EP_DOOR_LABEL_DRIFT", codes)

    def test_warning_repeated_shot_framing(self) -> None:
        plan = _ep1_valid_plan()
        plan.shots = [
            ShotPlan("r1", 0.0, 2.0, "elevator", "medium", "direct", ["hero"]),
            ShotPlan("r2", 2.0, 4.0, "elevator", "medium", "direct", ["hero"]),
            ShotPlan("r3", 4.0, 6.0, "elevator", "medium", "direct", ["hero"]),
        ]
        plan.initial_state = None
        plan.final_state = None
        brief = EpisodeBrief("bir-kat-yukari", 1, "voice.wav")
        report = self.validator.validate_episode(brief=brief, scene_plan=plan)
        self.assertTrue(report.ok)  # warning, not error
        self.assertIn("REPEATED_SHOT_FRAMING", {w.code for w in report.warnings})

    def test_legacy_bridge_templates_intact(self) -> None:
        expected = [
            REPO_ROOT / "templates" / "bridge" / "Bridge.tsx",
            REPO_ROOT / "templates" / "bridge" / "story.ts",
            REPO_ROOT / "templates" / "bridge" / "toon.ts",
            REPO_ROOT / "templates" / "audio" / "mix.py",
            REPO_ROOT / "templates" / "scripts" / "bridge-stills.mjs",
            REPO_ROOT / "templates" / "scripts" / "short_qa.py",
        ]
        for p in expected:
            self.assertTrue(p.exists(), msg=f"Legacy template missing: {p}")


if __name__ == "__main__":
    unittest.main()
