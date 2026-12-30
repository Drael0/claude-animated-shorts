import tempfile
import unittest
import wave
from pathlib import Path
import numpy as np

from engine.audio.sfx_manager import (
    SFXManager,
    SFXRequest,
    FreesoundClient,
    apply_occlusion,
    apply_sidechain_ducking,
    apply_silence_dropouts,
    apply_surface_filter,
)
from engine.captions.non_breaking_tr import chunk_words_non_breaking
from engine.rendering import (
    RENDER_LAYERS,
    SceneBlueprint,
    validate_chronology,
    validate_layer_order,
)


def _write_test_wav(path: Path, sr: int = 44100, dur: float = 0.6):
    t = np.arange(int(sr * dur), dtype=np.float32) / sr
    # Brief transient burst with leading/trailing silence for trim test
    sig = np.zeros_like(t)
    a, b = int(0.1 * sr), int(0.4 * sr)
    sig[a:b] = 0.5 * np.sin(2 * np.pi * 600.0 * t[a:b])
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((sig * 32767.0).astype(np.int16).tobytes())


class TestV4Architecture(unittest.TestCase):
    def test_sfx_manager_missing_reports_without_oscillator(self):
        with tempfile.TemporaryDirectory() as td:
            mgr = SFXManager(cache_dir=Path(td), client=FreesoundClient(api_key=""))
            res = mgr.resolve(SFXRequest(tag="door_wood_creak", duration_max=2.5, mood="tense"))
            self.assertEqual(res.status, "missing_silent")
            self.assertEqual(len(res.audio), 0)
            self.assertIsNotNone(res.warning)
            rep = mgr.missing_report()
            self.assertEqual(rep["missing_count"], 1)
            self.assertEqual(rep["missing_tags"][0]["tag"], "door_wood_creak")

    def test_sfx_manager_cache_hit_trim_and_surface(self):
        with tempfile.TemporaryDirectory() as td:
            wav_p = Path(td) / "step.wav"
            _write_test_wav(wav_p)
            mgr = SFXManager(cache_dir=Path(td), client=FreesoundClient(api_key=""))
            mgr.register_local_file("footstep", wav_p, surface="carpet")
            res = mgr.resolve(SFXRequest(tag="footstep", surface="carpet", target_db=-10.0))
            self.assertEqual(res.status, "cache_hit")
            # Leading/trailing 0.1s/0.2s dead silence trimmed (~0.33s remaining vs 0.6s raw)
            self.assertLess(len(res.audio) / res.sample_rate, 0.42)
            self.assertGreater(float(np.max(np.abs(res.audio))), 0.1)

    def test_surface_and_occlusion_filters_attenuate_highs(self):
        sr = 44100
        t = np.arange(sr // 2, dtype=np.float32) / sr
        high_tone = np.sin(2 * np.pi * 4000.0 * t).astype(np.float32)
        carpet = apply_surface_filter(high_tone, sr, "carpet")
        tile = apply_surface_filter(high_tone, sr, "tile")
        occluded = apply_occlusion(high_tone, sr, cutoff_hz=950.0)
        self.assertLess(float(np.mean(carpet ** 2)), float(np.mean(tile ** 2)) * 0.1)
        self.assertLess(float(np.mean(occluded ** 2)), float(np.mean(high_tone ** 2)) * 0.05)

    def test_sidechain_ducking_and_dramatic_silence_drop(self):
        sr = 44100
        bed = np.ones(sr * 2, dtype=np.float32) * 0.5
        vo = np.zeros(sr * 2, dtype=np.float32)
        vo[int(0.5 * sr):int(1.2 * sr)] = 0.6
        ducked = apply_sidechain_ducking(bed, vo, sr, duck_db=-6.5)
        self.assertLess(float(np.mean(ducked[int(0.7 * sr):int(1.0 * sr)])), 0.30)
        self.assertGreater(float(np.mean(ducked[int(0.05 * sr):int(0.2 * sr)])), 0.48)
        dropped = apply_silence_dropouts(bed, [(1.0, 1.5)], sr)
        self.assertAlmostEqual(float(np.max(np.abs(dropped[int(1.05 * sr):int(1.45 * sr)]))), 0.0, places=5)

    def test_layer_stack_order_and_chronology_guard(self):
        self.assertEqual(validate_layer_order(RENDER_LAYERS), [])
        bad = ["L4_CHARACTERS", "L2_FURNITURE_BACK"]
        self.assertTrue(len(validate_layer_order(bad)) > 0)

        bp = SceneBlueprint(location_id="corridor_7", floor_type="carpet")
        self.assertEqual(bp.door_number_end, "6B")

        shots = [
            {"id": "S1", "scene": "corridor_7", "start": 10.0, "end": 12.0},
            {"id": "S2", "scene": "corridor_7", "start": 12.0, "end": 14.0, "flash_forward": True},
        ]
        viols = validate_chronology(shots, {"corridor_7": 29.0})
        self.assertEqual(len(viols), 1)
        self.assertIn("S1", viols[0])

    def test_non_breaking_turkish_tokens(self):
        raw = [
            {"segment_id": 1, "word": w, "start": i * 0.25, "end": (i + 1) * 0.25}
            for i, w in enumerate(["Saat", "ikiyi", "on", "üç", "geçiyordu."])
        ]
        cards = chunk_words_non_breaking(raw, target_words=3, max_words=4)
        # "ikiyi on üç" must stay intact inside a single card!
        self.assertTrue(any("ikiyi on üç" in c["text"] for c in cards), msg=f"cards={cards}")

        raw2 = [
            {"segment_id": 2, "word": w, "start": i * 0.25, "end": (i + 1) * 0.25}
            for i, w in enumerate(["Burası", "artık", "7.", "kat", "olmalıydı."])
        ]
        cards2 = chunk_words_non_breaking(raw2, target_words=3, max_words=4)
        self.assertTrue(any("7. kat" in c["text"] for c in cards2), msg=f"cards2={cards2}")


if __name__ == "__main__":
    unittest.main()
