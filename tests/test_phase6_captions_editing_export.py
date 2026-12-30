"""Phase 6 unit and integration tests for captions, editing, pacing, export, retention, and render bridge."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from engine.atmosphere import get_visual_style
from engine.captions import (
    WordToken,
    build_caption_track,
    caption_style_for_profile,
    to_srt,
    to_vtt,
    validate_safe_area,
)
from engine.director import DirectorialEngine, NarrativeBeat
from engine.editing import (
    EditClip,
    PacingContext,
    build_edit_timeline,
    compute_pacing_decision,
)
from engine.export import (
    MANIFEST_SCHEMA_VERSION,
    build_render_manifest,
    check_disk_space,
    get_export_profile,
    list_export_profiles,
    resolve_temp_dir,
    write_render_manifest,
)
from engine.lighting import plan_scene_lighting
from engine.retention import analyze_retention
from engine.schema.types import (
    CharacterOutfit,
    CharacterRuntimeState,
    CharacterSheet,
    CreativeBrief,
    EpisodeBrief,
    LocationSheet,
    ProjectSettings,
    SceneEvent,
    WorldState,
)


def _make_sample_pipeline(style_id: str = "dark_mystery", pacing: str = "slow"):
    vs = get_visual_style(style_id)
    style = vs.to_engine_style_profile()
    style.pacing = pacing  # type: ignore[assignment]
    project = ProjectSettings(
        series_id="series-x",
        series_name="Deneme Serisi",
        default_style_profile=style_id,
        single_narrator_only=True,
    )
    chars = {
        "c1": CharacterSheet("c1", "Lead", "#e8c3a0", "#2a1f1b", "short", outfits={"default": CharacterOutfit("default", "#3a4a5e")})
    }
    locs = {
        "corridor": LocationSheet("corridor", "Corridor", door_numbers={"d6": "6B"}),
        "room": LocationSheet("room", "Room"),
    }
    init = WorldState("series-x", 1, characters={"c1": CharacterRuntimeState("c1", "corridor", "default")})
    brief = EpisodeBrief(
        series_id="series-x",
        episode=1,
        narrator_voice_path="/home/antigravity/ses-proje/voice/voice.wav",
        creative_brief=CreativeBrief(desired_feeling="Koridor giderek daha karanlık hissettirsin"),
    )
    beats = [
        NarrativeBeat("b1", "corridor", 2.0, beat_kind="atmosphere", silent=True, emotion_intensity=0.8),
        NarrativeBeat("b2", "corridor", 2.5, beat_kind="direct", characters=["c1"], focus_character="c1"),
        NarrativeBeat("b3", "room", 2.2, beat_kind="reaction", characters=["c1"], focus_character="c1", events=[SceneEvent("door_open", 0.5)]),
    ]
    d_plan = DirectorialEngine(characters=chars, locations=locs, style=style, project=project).plan_episode(
        brief=brief, beats=beats, initial_state=init
    )
    l_plan = plan_scene_lighting(director_plan=d_plan, brief=brief, style=style_id)
    return project, style, brief, d_plan, l_plan


class TestPhase6CaptionsEditingExport(unittest.TestCase):
    def test_turkish_word_timing_wrapping_and_srt_vtt_export(self) -> None:
        words = [
            WordToken("İçeride", 0.0, 0.45),
            WordToken("garip", 0.48, 0.85),
            WordToken("bir", 0.88, 1.05),
            WordToken("ışık", 1.08, 1.42),
            WordToken("çizgisi", 1.95, 2.40),  # pause gap forces new cue
            WordToken("görünüyordu.", 2.45, 3.05),
            WordToken("Şüpheliydi!", 3.12, 3.65),
        ]
        st = caption_style_for_profile("dark_mystery")
        track = build_caption_track(
            words=words,
            style=st,
            enabled=True,
            emphasis_keywords={"ışık", "şüpheliydi"},
        )
        self.assertEqual(track.source, "words_json")
        self.assertGreaterEqual(len(track.cues), 2)
        # Turkish emphasis check (i -> İ, ı -> I)
        all_emph = [w for c in track.cues for w in c.emphasis_words]
        self.assertIn("ışık", all_emph)
        self.assertIn("Şüpheliydi!", all_emph)

        srt = to_srt(track)
        vtt = to_vtt(track)
        self.assertIn("00:00:00,000 -->", srt)
        self.assertIn("İçeride", srt)
        self.assertTrue(vtt.startswith("WEBVTT"))
        self.assertIn("00:00:00.000 -->", vtt)
        self.assertIn("görünüyordu.", vtt)

        # Round-trip JSON keeps UTF-8 characters
        parsed = json.loads(track.to_json())
        self.assertEqual(parsed["cues"][0]["words"][0]["text"], "İçeride")

    def test_caption_disable_and_audio_fallback(self) -> None:
        disabled = build_caption_track(words=[WordToken("Test", 0.0, 0.5)], enabled=False)
        self.assertFalse(disabled.enabled)
        self.assertEqual(disabled.source, "disabled")
        self.assertEqual(disabled.cues, [])

        fb = build_caption_track(fallback_spans=[(0.5, 1.8), (2.2, 3.6)], style="noir", enabled=True)
        self.assertEqual(fb.source, "audio_fallback")
        self.assertEqual(len(fb.cues), 2)

    def test_caption_styles_differ_and_safe_area_validated(self) -> None:
        s_anim = caption_style_for_profile("stylized_animation")
        s_noir = caption_style_for_profile("noir")
        self.assertNotEqual(s_anim.animation, s_noir.animation)
        self.assertNotEqual(s_anim.highlight_color_hex, s_noir.highlight_color_hex)
        self.assertTrue(validate_safe_area(s_anim, 1080, 1920)["safe"])
        self.assertTrue(validate_safe_area(s_noir, 1440, 2560)["safe"])

        bad = caption_style_for_profile("noir")
        bad.anchor_y_fraction = 0.96  # inside bottom UI overlay
        self.assertFalse(validate_safe_area(bad, 1080, 1920)["safe"])

    def test_pacing_engine_varies_by_drama_not_uniform_slices(self) -> None:
        hook = compute_pacing_decision(PacingContext(beat_kind="direct", importance=0.8, style_pacing="energetic", is_hook=True))
        tension = compute_pacing_decision(PacingContext(beat_kind="atmosphere", tension=0.9, emotion_intensity=0.85, style_pacing="slow"))
        cliff = compute_pacing_decision(PacingContext(beat_kind="reaction", tension=0.9, is_cliffhanger=True, style_pacing="slow"))

        self.assertLess(hook.duration_multiplier, tension.duration_multiplier)
        self.assertGreater(tension.allow_silence_tail_s, 0.0)
        self.assertEqual(cliff.recommended_transition, "dip_black")
        self.assertGreater(cliff.allow_silence_tail_s, 0.4)

    def test_edit_timeline_jl_cuts_inserts_and_branding(self) -> None:
        project, style, brief, d_plan, _ = _make_sample_pipeline("dark_mystery", "slow")
        tl = build_edit_timeline(
            director_plan=d_plan,
            project=project,
            episode=1,
            style_pacing=style.pacing,
            caption_style_id=style.style_id,
            include_intro_card=True,
            include_outro_card=True,
            include_recap=True,
        )
        self.assertIsNotNone(tl.intro_card)
        self.assertIsNotNone(tl.recap_card)
        self.assertIsNotNone(tl.outro_card)
        self.assertEqual(tl.narrator_voice_id, "narrator_main")
        self.assertEqual(tl.caption_style_id, "dark_mystery")

        dur_before = tl.total_duration_s
        ins = EditClip("ins01", "ins_sh", "corridor", "insert", "symbolic", 0.0, 1.0, notes="key detail")
        tl.add_insert_shot(tl.clips[0].clip_id, ins)
        self.assertTrue(tl.clips[1].is_insert)
        self.assertAlmostEqual(tl.total_duration_s, dur_before + 1.0, delta=0.05)

    def test_export_profiles_2k_disk_check_and_tmp_safety(self) -> None:
        profiles = list_export_profiles()
        ids = {p.profile_id for p in profiles}
        self.assertTrue({"youtube_shorts", "tiktok", "instagram_reels", "generic_vertical"}.issubset(ids))

        yt = get_export_profile("youtube_shorts")
        tt = get_export_profile("tiktok")
        self.assertNotEqual(yt.target_lufs, tt.target_lufs)
        self.assertNotEqual(yt.video_bitrate, tt.video_bitrate)

        # 1440x2560 (2K) vertical compatibility
        yt_2k = yt.with_resolution(1440, 2560)
        self.assertEqual((yt_2k.width, yt_2k.height), (1440, 2560))
        self.assertEqual(yt_2k.video_bitrate, "18M")

        disk = check_disk_space("/home/antigravity", min_free_gb=0.5)
        self.assertTrue(disk["ok"])
        with tempfile.TemporaryDirectory() as td:
            old = os.environ.get("REMOTION_TMP")
            try:
                os.environ["REMOTION_TMP"] = td
                self.assertEqual(resolve_temp_dir("/tmp/fallback"), Path(td))
            finally:
                if old is None:
                    os.environ.pop("REMOTION_TMP", None)
                else:
                    os.environ["REMOTION_TMP"] = old

    def test_retention_analyzer_reports_structural_risks_only(self) -> None:
        project, style, brief, d_plan, _ = _make_sample_pipeline("noir", "measured")
        tl = build_edit_timeline(director_plan=d_plan, project=project, episode=1, style_pacing=style.pacing)
        rep = analyze_retention(tl)
        self.assertIn("does NOT predict views", rep.disclaimer)
        self.assertEqual(rep.shot_count, len(tl.clips))
        self.assertTrue(rep.cliffhanger_present)

    def test_render_manifest_bridge_links_phases_3_5_6(self) -> None:
        project, style, brief, d_plan, l_plan = _make_sample_pipeline("dark_mystery", "slow")
        tl = build_edit_timeline(director_plan=d_plan, project=project, episode=1, style_pacing=style.pacing)
        track = build_caption_track(words=[WordToken("Sessiz", 0.0, 0.5), WordToken("koridor.", 0.55, 1.1)], style=style.style_id)
        prof = get_export_profile("youtube_shorts")
        manifest = build_render_manifest(
            director_plan=d_plan,
            lighting_plan=l_plan,
            edit_timeline=tl,
            caption_track=track,
            export_profile=prof,
        )
        self.assertEqual(manifest["schema_version"], MANIFEST_SCHEMA_VERSION)
        self.assertIn("character_lighting", manifest)
        self.assertIn("lighting_plan", manifest)
        self.assertIn("edit_timeline", manifest)
        self.assertIn("captions", manifest)
        with tempfile.TemporaryDirectory() as td:
            out = write_render_manifest(manifest, Path(td) / "render_manifest.json")
            self.assertTrue(out.exists())
            loaded = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(loaded["export_profile"]["profile_id"], "youtube_shorts")


if __name__ == "__main__":
    unittest.main()
