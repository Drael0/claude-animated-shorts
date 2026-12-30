"""Phase 4 unit and integration tests for engine/audio/."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from engine.audio import (
    SR,
    AmbienceLayerConfig,
    MixOptions,
    MusicCue,
    NarratorFXSegment,
    SingleNarratorViolationError,
    apply_spatial,
    build_foley_from_scene_plan,
    compute_spatial_params,
    list_foley_types,
    load_narrator_track,
    lufs,
    mix_episode,
    register_foley,
    render_ambience,
    render_score,
    true_peak,
    validate_single_narrator,
)
from engine.audio.adapter import write_wav
from engine.director import DirectorialEngine, NarrativeBeat
from engine.schema.types import (
    CharacterOutfit,
    CharacterRuntimeState,
    CharacterSheet,
    CreativeBrief,
    EpisodeBrief,
    LocationSheet,
    ProjectSettings,
    SceneEvent,
    ScenePlan,
    ShotPlan,
    StyleProfile,
    WorldState,
)

REAL_VOICE_PATH = "/home/antigravity/ses-proje/voice/voice.wav"


def _make_dummy_context() -> tuple[ProjectSettings, StyleProfile, dict[str, CharacterSheet], dict[str, LocationSheet]]:
    project = ProjectSettings(
        series_id="test-series",
        series_name="Test Series",
        default_style_profile="thriller",
        single_narrator_only=True,
    )
    style = StyleProfile(
        style_id="thriller",
        name="Psychological Thriller",
        pacing="measured",
        audio_mood="dark suspense thriller",
    )
    chars = {
        "c1": CharacterSheet(
            character_id="c1",
            name="Lead",
            skin_color="#e8c3a0",
            hair_color="#2a1f1b",
            hair_style="short",
            outfits={"default": CharacterOutfit("default", "#3a4a5e")},
        )
    }
    locs = {
        "corridor": LocationSheet(location_id="corridor", name="Apartment Corridor", door_numbers={"d6": "6B"}),
    }
    return project, style, chars, locs


class TestPhase4Audio(unittest.TestCase):
    def test_single_narrator_rejects_extra_tts_voices(self) -> None:
        project, _, _, _ = _make_dummy_context()
        brief = EpisodeBrief(
            series_id="test-series",
            episode=1,
            narrator_voice_path=REAL_VOICE_PATH,
            extra_tts_voices=["second_actor_tts.wav"],
        )
        with self.assertRaises(SingleNarratorViolationError):
            validate_single_narrator(brief, project)

    def test_single_narrator_rejects_empty_voice_path(self) -> None:
        project, _, _, _ = _make_dummy_context()
        brief = EpisodeBrief(series_id="test-series", episode=1, narrator_voice_path="   ")
        with self.assertRaises(SingleNarratorViolationError):
            validate_single_narrator(brief, project)

    def test_narrator_fx_presets_preserve_single_voice(self) -> None:
        project, _, _, _ = _make_dummy_context()
        with tempfile.TemporaryDirectory() as td:
            wav_path = str(Path(td) / "voice.wav")
            t = np.arange(SR * 2) / SR
            sig = 0.25 * (np.sin(2 * np.pi * 220 * t) + 0.5 * np.sin(2 * np.pi * 3200 * t))
            write_wav(wav_path, sig, bits=16)

            brief = EpisodeBrief(series_id="test-series", episode=1, narrator_voice_path=wav_path)
            dry, _ = load_narrator_track(brief, project, duration_s=2.0)
            fx_track, _ = load_narrator_track(
                brief,
                project,
                duration_s=2.0,
                fx_segments=[
                    NarratorFXSegment(0.0, 0.7, "phone"),
                    NarratorFXSegment(0.7, 1.4, "behind_door"),
                    NarratorFXSegment(1.4, 2.0, "distant_room"),
                ],
            )
            self.assertEqual(dry.shape, fx_track.shape)
            # Behind-door / phone filtering should noticeably change energy/waveform vs dry
            diff_rms = float(np.sqrt(np.mean((dry - fx_track) ** 2)))
            self.assertGreater(diff_rms, 0.02)

    def test_foley_matches_scene_plan_dedups_and_extensible(self) -> None:
        register_foley("custom_ping", lambda intensity, r, meta: np.sin(2 * np.pi * 1000 * np.arange(int(0.08 * SR)) / SR) * intensity * 0.4, cooldown_s=0.1)
        self.assertIn("custom_ping", list_foley_types())

        plan = ScenePlan(
            series_id="s",
            episode=1,
            shots=[
                ShotPlan(
                    shot_id="sh1",
                    start_s=0.0,
                    end_s=3.0,
                    location_id="corridor",
                    shot_type="medium",
                    beat_kind="silent_action",
                    events=[
                        SceneEvent("footstep", time_s=0.4, actor_id="c1", detail={"source_x": -1.5, "distance_m": 2.0}),
                        SceneEvent("footstep", time_s=0.45, actor_id="c1"),  # duplicate inside cooldown -> suppressed
                        SceneEvent("door_open", time_s=1.2, target_id="d6", detail={"source_x": 1.8, "distance_m": 1.5}),
                        SceneEvent("custom_ping", time_s=2.0),
                        SceneEvent("nonexistent_alien_sound", time_s=2.4),  # unmatched, not invented
                    ],
                )
            ],
        )
        res = build_foley_from_scene_plan(plan, total_samples=SR * 3, seed=7)
        self.assertEqual(len(res.cues), 3)
        self.assertEqual(res.suppressed_duplicates, 1)
        self.assertEqual(res.unmatched_events, ["sh1:nonexistent_alien_sound"])
        # Timing check: energy must exist right after t=0.4s and be near-silent before t=0.35s
        pre_rms = float(np.sqrt(np.mean(res.stem[:, : int(0.35 * SR)] ** 2)))
        hit_rms = float(np.sqrt(np.mean(res.stem[:, int(0.40 * SR) : int(0.55 * SR)] ** 2)))
        self.assertLess(pre_rms, 1e-6)
        self.assertGreater(hit_rms, 1e-2)

    def test_spatial_pan_distance_and_acoustic_filters(self) -> None:
        left_p = compute_spatial_params(source_x=-2.5, camera_x=0.0, distance_m=1.2, acoustic_space="open_space")
        right_p = compute_spatial_params(source_x=2.5, camera_x=0.0, distance_m=1.2, acoustic_space="open_space")
        far_p = compute_spatial_params(source_x=0.0, camera_x=0.0, distance_m=8.0, acoustic_space="open_space")
        wall_p = compute_spatial_params(source_x=0.0, camera_x=0.0, distance_m=1.2, acoustic_space="behind_wall")

        self.assertLess(left_p.pan, -0.5)
        self.assertGreater(right_p.pan, 0.5)
        self.assertLess(far_p.gain, left_p.gain)
        self.assertLess(far_p.lp_cutoff_hz, left_p.lp_cutoff_hz)
        self.assertLess(wall_p.lp_cutoff_hz, 600.0)

        t = np.arange(int(0.4 * SR)) / SR
        burst = np.sin(2 * np.pi * 1200 * t) * np.exp(-t / 0.15)
        st_left = apply_spatial(burst, left_p)
        st_right = apply_spatial(burst, right_p)
        self.assertGreater(np.mean(st_left[0] ** 2), np.mean(st_left[1] ** 2) * 2.0)
        self.assertGreater(np.mean(st_right[1] ** 2), np.mean(st_right[0] ** 2) * 2.0)

    def test_ambience_toggle_and_intensity(self) -> None:
        n = SR * 2
        off = render_ambience([AmbienceLayerConfig("rain", enabled=False, intensity=0.8)], n, seed=5)
        low = render_ambience([AmbienceLayerConfig("rain", enabled=True, intensity=0.25)], n, seed=5)
        high = render_ambience([AmbienceLayerConfig("rain", enabled=True, intensity=0.85)], n, seed=5)
        self.assertAlmostEqual(float(np.max(np.abs(off))), 0.0, places=9)
        self.assertGreater(float(np.mean(high ** 2)), float(np.mean(low ** 2)) * 5.0)

    def test_score_dropout_and_seed_variation(self) -> None:
        n = SR * 4
        silent = render_score([MusicCue(0.0, 2.0, emotion="tension", intensity=0.7, dropout=True)], n, seed=11)
        self.assertAlmostEqual(float(np.max(np.abs(silent))), 0.0, places=9)

        cues = [MusicCue(0.0, 2.0, emotion="tension", intensity=0.7), MusicCue(2.0, 4.0, emotion="mystery", intensity=0.6)]
        s1 = render_score(cues, n, seed=101)
        s2 = render_score(cues, n, seed=999)
        self.assertGreater(float(np.mean(s1 ** 2)), 1e-5)
        # Different seeds should produce measurably different music
        diff = float(np.sqrt(np.mean((s1 - s2) ** 2)))
        self.assertGreater(diff, 0.01)

    def test_end_to_end_mix_with_real_voice_and_ebur128(self) -> None:
        self.assertTrue(os.path.exists(REAL_VOICE_PATH), f"Missing test voice: {REAL_VOICE_PATH}")
        project, style, chars, locs = _make_dummy_context()
        init_state = WorldState(
            series_id="test-series",
            episode=1,
            story_time_label="night_1",
            characters={"c1": CharacterRuntimeState("c1", "corridor", "default")},
        )
        director = DirectorialEngine(characters=chars, locations=locs, style=style, project=project)
        brief = EpisodeBrief(
            series_id="test-series",
            episode=1,
            narrator_voice_path=REAL_VOICE_PATH,
            creative_brief=CreativeBrief(lighting_and_audio_notes="subtle rain, tension dropout"),
        )
        beats = [
            NarrativeBeat(
                beat_id="b1",
                location_id="corridor",
                duration_hint_s=2.4,
                beat_kind="atmosphere",
                events=[SceneEvent("footstep", 0.5, actor_id="c1", detail={"source_x": -1.2, "distance_m": 2.2})],
                silent=True,
                emotion_intensity=0.8,
            ),
            NarrativeBeat(
                beat_id="b2",
                location_id="corridor",
                duration_hint_s=2.8,
                beat_kind="direct",
                characters=["c1"],
                focus_character="c1",
                events=[
                    SceneEvent("button_press", 0.4, target_id="btn6", detail={"source_x": 0.8, "distance_m": 1.1, "elevator_chime": True}),
                    SceneEvent("door_open", 1.5, target_id="d6", detail={"source_x": 1.2, "distance_m": 1.6}),
                ],
                has_impact=True,
            ),
        ]
        plan = director.plan_episode(brief=brief, beats=beats, initial_state=init_state)
        with tempfile.TemporaryDirectory() as td:
            rep = mix_episode(
                plan=plan,
                brief=brief,
                project=project,
                style=style,
                locations=locs,
                output_dir=td,
                options=MixOptions(duration_s=6.0, voice_start_offset_s=0.0, run_ffmpeg_check=True),
            )
            self.assertTrue(os.path.exists(rep.mix_path))
            for k in ("narrator", "foley", "ambience", "music"):
                self.assertTrue(os.path.exists(rep.stems[k]), f"Missing stem {k}")
            self.assertTrue(os.path.exists(Path(td) / "audio_report.json"))
            self.assertAlmostEqual(rep.integrated_lufs, -15.0, delta=1.5)
            self.assertLessEqual(rep.true_peak_dbtp, -1.0)
            self.assertIsNotNone(rep.ffmpeg_ebur128.get("integrated_lufs"))
            self.assertIn("enabled_rain_from_creative_notes", rep.creative_notes_applied)


if __name__ == "__main__":
    unittest.main()
