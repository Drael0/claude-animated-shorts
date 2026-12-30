"""Phase 7 tests for pipeline orchestrator, retry/checkpoint, and negative QA detection."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from engine.audio.adapter import SR, write_wav
from engine.export import get_export_profile
from engine.pipeline import PipelineStage, ProductionPipeline
from engine.qa import (
    analyze_audio_file,
    analyze_visual_video,
    build_unified_qa_report,
    capture_resource_snapshot,
)


class TestPhase7PipelineAndQA(unittest.TestCase):
    def test_pipeline_retry_and_checkpoint_resume(self) -> None:
        attempts = {"flaky": 0, "step1": 0}

        def step1(ctx):
            attempts["step1"] += 1
            return "ok1"

        def flaky(ctx):
            attempts["flaky"] += 1
            if attempts["flaky"] == 1:
                raise RuntimeError("transient glitch")
            return "ok2"

        with tempfile.TemporaryDirectory() as td:
            pipe = ProductionPipeline(
                run_id="r1",
                output_dir=td,
                stages=[
                    PipelineStage("step1", step1, max_retries=1),
                    PipelineStage("flaky", flaky, max_retries=2),
                ],
            )
            res1 = pipe.run(resume=True)
            self.assertTrue(res1["success"])
            self.assertEqual(attempts["step1"], 1)
            self.assertEqual(attempts["flaky"], 2)

            # Second run with resume=True skips already completed stages
            res2 = pipe.run(resume=True)
            self.assertTrue(res2["success"])
            self.assertEqual(attempts["step1"], 1)
            self.assertEqual(attempts["flaky"], 2)
            self.assertTrue(all(r["status"] == "skipped_cached" for r in res2["records"]))

    def test_pipeline_stops_and_reports_failed_stage(self) -> None:
        def boom(ctx):
            raise ValueError("bad input")

        def after(ctx):
            return "should_not_run"

        with tempfile.TemporaryDirectory() as td:
            pipe = ProductionPipeline(
                run_id="r_fail",
                output_dir=td,
                stages=[
                    PipelineStage("boom", boom, max_retries=1),
                    PipelineStage("after", after, max_retries=1),
                ],
            )
            res = pipe.run(resume=False)
            self.assertFalse(res["success"])
            self.assertEqual(res["failed_stage"], "boom")
            self.assertIn("bad input", res["error"])
            self.assertNotIn("after", res["artifacts"])

    def test_visual_qa_catches_real_black_video(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            black_mp4 = Path(td) / "black.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-f", "lavfi", "-i", "color=c=black:s=160x284:r=10:d=1.5",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(black_mp4),
                ],
                check=True,
            )
            checks = analyze_visual_video(black_mp4)
            by_id = {c.check_id: c for c in checks}
            self.assertEqual(by_id["black_frames"].status, "FAIL")
            self.assertTrue(by_id["black_frames"].critical)
            # Subjective checks must remain honestly UNVERIFIED
            self.assertEqual(by_id["character_anatomy_subjective"].status, "UNVERIFIED")

    def test_audio_qa_catches_real_clipped_audio(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            wav_p = Path(td) / "clipped.wav"
            t = np.arange(SR * 1) / SR
            # Heavily clipped square-ish signal
            sig = np.clip(np.sin(2 * np.pi * 440.0 * t) * 4.0, -1.0, 1.0)
            write_wav(str(wav_p), sig, bits=16)
            checks = analyze_audio_file(wav_p, target_lufs=-14.0)
            by_id = {c.check_id: c for c in checks}
            self.assertEqual(by_id["clipping"].status, "FAIL")
            self.assertTrue(by_id["clipping"].critical)

    def test_unified_report_blocks_export_on_critical_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            black_mp4 = Path(td) / "black_silent.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-f", "lavfi", "-i", "color=c=black:s=160x284:r=10:d=1.0",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(black_mp4),
                ],
                check=True,
            )
            rep = build_unified_qa_report(
                run_id="neg",
                series_id="s",
                episode=1,
                final_video_path=black_mp4,
                export_profile=get_export_profile("youtube_shorts"),
            )
            self.assertTrue(rep.export_blocked)
            self.assertGreaterEqual(rep.counts()["FAIL"], 2)
            self.assertGreaterEqual(rep.counts()["UNVERIFIED"], 1)

    def test_resource_snapshot_reports_cpu_fallback_explicitly(self) -> None:
        snap = capture_resource_snapshot("/home/antigravity")
        self.assertGreaterEqual(snap["cpu_count"], 1)
        self.assertGreater(snap["disk_free_gb"], 1.0)
        self.assertIn("cpu_fallback", snap)
        self.assertIn("gpu_name", snap)


if __name__ == "__main__":
    unittest.main()
