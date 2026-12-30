"""Tests for engine.series_memory (SeriesBible & SharedAssetRegistry) and engine.look25d."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from engine.look25d import (
    COLD_MYSTERY_25D,
    NIGHT_SUSPENSE_25D,
    WARM_DAYLIGHT_25D,
    build_contact_sheet_command,
    get_look25d_preset,
)
from engine.series_memory import (
    CharacterLock,
    EpisodeSummary,
    LocationLock,
    SeriesBible,
)


class TestSeriesMemory(unittest.TestCase):
    def _make_sample_bible(self, tmpdir: Path) -> SeriesBible:
        sb = SeriesBible(
            series_id="test_series",
            title="Test Serisi",
            root_dir=tmpdir,
            narrator_voice_id="liam_tr_v4",
            caption_locale="tr-TR",
        )
        sb.lock_character(CharacterLock(
            character_id="mert",
            display_name="Mert",
            palette={"skin": "#F0DAC0", "hair": "#4A3224", "jacket": "#2D6B75", "pants": "#2C303D"},
            hair_style="swept",
            mustache=False,
        ))
        sb.lock_location(LocationLock(
            location_id="corridor_7",
            display_name="7. Kat Koridoru",
            door_numbers=["6A", "6B"],
            lighting_palette={"key_light_color": "#6ACAE0", "sconce_glow_color": "#D9B45B"},
            key_props=["elevator_7", "door_6b_plaque"],
        ))
        sample_img = tmpdir / "ep1_phone.png"
        sample_img.write_bytes(b"\x89PNG\r\n\x1a\nFAKEIMAGEv1")
        sb.register_shared_asset(
            asset_id="photo_6b_ep1_end",
            source_file=sample_img,
            kind="phone_photo",
            source_episode=1,
            description="Ep1 final phone photo of door 6B",
        )
        sb.record_episode(EpisodeSummary(
            episode=1,
            title="Bölüm 1",
            end_location="bedroom",
            end_time_label="08:42",
            door_states={"6B": "closed"},
            held_props={"mert": ["phone"]},
            active_clues=["elevator_goes_to_7", "photo_taken_from_inside"],
            registered_assets=["photo_6b_ep1_end"],
            cliffhanger="Fotoğraf dairenin içinden çekilmişti.",
        ))
        sb.save()
        return sb

    def test_roundtrip_and_valid_ep2(self):
        with tempfile.TemporaryDirectory() as td:
            sb = self._make_sample_bible(Path(td))
            loaded = SeriesBible.load(sb.bible_path)
            self.assertEqual(loaded.latest_episode().episode, 1)
            report = loaded.validate_episode_plan({
                "narrator_voice_id": "liam_tr_v4",
                "characters": {"mert": {"palette": {"jacket": "#2D6B75"}, "hair_style": "swept"}},
                "locations": {"corridor_7": {"door_numbers": ["6A", "6B"], "lighting_palette": {"key_light_color": "#6ACAE0"}}},
                "shots": [{"id": "E2_S01", "shared_asset_id": "photo_6b_ep1_end"}],
            })
            self.assertTrue(report.ok)
            self.assertEqual(report.errors, [])
            self.assertEqual(report.warnings, [])

    def test_catches_palette_door_narrator_and_missing_asset_drift(self):
        with tempfile.TemporaryDirectory() as td:
            sb = self._make_sample_bible(Path(td))
            report = sb.validate_episode_plan({
                "narrator_voice_id": "other_voice",
                "characters": {"mert": {"palette": {"jacket": "#FF0000"}, "hair_style": "parted"}},
                "locations": {"corridor_7": {"door_numbers": ["7A", "7B"], "lighting_palette": {"key_light_color": "#00FF00"}}},
                "shots": [
                    {"id": "E2_S01", "shared_asset_id": "nonexistent_photo"},
                    {"id": "E2_S02", "references_previous_scene": True},
                ],
            })
            self.assertFalse(report.ok)
            self.assertGreaterEqual(len(report.errors), 5)
            self.assertEqual(len(report.warnings), 1)

    def test_detects_tampered_shared_asset_hash(self):
        with tempfile.TemporaryDirectory() as td:
            sb = self._make_sample_bible(Path(td))
            asset_path = sb.get_shared_asset("photo_6b_ep1_end", verify_hash=True)
            asset_path.write_bytes(b"TAMPERED_DATA")
            with self.assertRaises(ValueError):
                sb.get_shared_asset("photo_6b_ep1_end", verify_hash=True)

    def test_bir_kat_yukari_seeded_bible_if_present(self):
        bp = REPO / "projects" / "bir_kat_yukari" / "series_bible.json"
        if not bp.exists():
            self.skipTest("Seeded bir_kat_yukari series_bible.json not present")
        sb = SeriesBible.load(bp)
        self.assertIn("mert", sb.characters)
        self.assertIn("caretaker", sb.characters)
        self.assertIn("photo_6b_ep1_end", sb.shared_assets)
        p = sb.get_shared_asset("photo_6b_ep1_end", verify_hash=True)
        self.assertTrue(p.exists())


class TestLook25D(unittest.TestCase):
    def test_presets_and_contact_sheet(self):
        self.assertEqual(get_look25d_preset("warm_daylight"), WARM_DAYLIGHT_25D)
        self.assertEqual(get_look25d_preset("night_suspense"), NIGHT_SUSPENSE_25D)
        self.assertEqual(get_look25d_preset("cold_mystery"), COLD_MYSTERY_25D)
        with self.assertRaises(KeyError):
            get_look25d_preset("unknown_style")
        cmd = build_contact_sheet_command("in.mp4", "sheet.png", fps=0.5, width=360, cols=5, rows=4)
        self.assertEqual(cmd[0], "ffmpeg")
        self.assertIn("tile=5x4", " ".join(cmd))

    def test_brush_ink_js_exists_and_has_no_math_random(self):
        js = (REPO / "engine" / "look25d" / "brush_ink.js").read_text(encoding="utf-8")
        self.assertIn("inkRing", js)
        self.assertIn("brushStroke", js)
        self.assertIn("clampReachLocal", js)
        self.assertNotIn("Math.random()", js)

    def test_v5_actor_bridge_and_hybrid_photo_lock(self):
        bridge = (REPO / "engine" / "look25d" / "runtime3d" / "v5_actor_bridge.js").read_text(encoding="utf-8")
        self.assertIn("createV5Actor", bridge)
        self.assertIn("actV5", bridge)
        self.assertIn("resolveEmotionV5", bridge)
        self.assertNotIn("from \"/cartoon/person.js\"", bridge)
        self.assertNotIn("from './person.js'", bridge)
        page_html = (REPO / "engine" / "look25d" / "runtime3d" / "page.html").read_text(encoding="utf-8")
        self.assertIn("/cartoon/v5_engine_core.js", page_html)
        bp = REPO / "projects" / "bir_kat_yukari" / "series_bible.json"
        if bp.exists():
            sb = SeriesBible.load(bp)
            self.assertIn("photo_6b_ep1_hybrid_25d", sb.shared_assets)
            self.assertTrue(sb.get_shared_asset("photo_6b_ep1_hybrid_25d", verify_hash=True).exists())


if __name__ == "__main__":
    unittest.main()
