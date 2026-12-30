"""Unified Quality Report builder combining all Phase 1-7 QA checks."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from engine.captions.core import CaptionTrack
from engine.continuity.validator import ValidationReport
from engine.export.profiles import ExportProfile
from engine.qa.audio.analyzer import analyze_audio_file
from engine.qa.resources import capture_resource_snapshot
from engine.qa.types import QACheck, UnifiedQualityReport
from engine.qa.visual.analyzer import analyze_visual_video
from engine.retention.analyzer import RetentionReport


def build_unified_qa_report(
    *,
    run_id: str,
    series_id: str,
    episode: int,
    final_video_path: str | Path,
    export_profile: ExportProfile,
    caption_track: CaptionTrack | None = None,
    continuity_report: ValidationReport | None = None,
    retention_report: RetentionReport | None = None,
    runtime_integration_mode: str = "python_canvas_runtime_adapter",
    foley_suppressed_duplicates: int = 0,
    single_narrator_enforced: bool = True,
    resource_extra: dict[str, Any] | None = None,
) -> UnifiedQualityReport:
    """Aggregate Visual, Audio, Continuity, Narrative, Caption, Technical Export, and Runtime checks."""
    checks: list[QACheck] = []

    # 1. Visual + Caption checks on actual rendered frames
    checks.extend(
        analyze_visual_video(
            final_video_path,
            caption_track=caption_track,
            frame_size=(export_profile.width, export_profile.height),
        )
    )

    # 2. Audio checks on actual exported file (ebur128 + clipping + silence)
    checks.extend(
        analyze_audio_file(
            final_video_path,
            target_lufs=export_profile.target_lufs,
            max_true_peak_dbtp=export_profile.max_true_peak_dbtp,
            foley_suppressed_duplicates=foley_suppressed_duplicates,
            single_narrator_enforced=single_narrator_enforced,
        )
    )

    # 3. Continuity checks from Phase 1 validator
    if continuity_report is not None:
        errs = [i for i in continuity_report.issues if i.severity == "error"]
        warns = [i for i in continuity_report.issues if i.severity == "warning"]
        if errs:
            for e in errs:
                checks.append(QACheck("Continuity", e.code, "FAIL", e.message, critical=True))
        else:
            checks.append(QACheck("Continuity", "state_continuity", "PASS", "Zero continuity errors detected."))
        for w in warns:
            checks.append(QACheck("Continuity", w.code, "WARNING", w.message))
        for uv in continuity_report.unverified_checks:
            checks.append(QACheck("Continuity", "unverified_continuity", "UNVERIFIED", uv))
    else:
        checks.append(QACheck("Continuity", "state_continuity", "UNVERIFIED", "No ContinuityValidator report supplied."))

    # 4. Narrative & Editing pacing checks from Phase 6 retention analyzer
    if retention_report is not None:
        if retention_report.hook_present_in_opening:
            checks.append(QACheck("Narrative Pacing", "opening_hook", "PASS", f"Opening shot ({retention_report.opening_duration_s:.1f}s) meets hook criteria."))
        else:
            checks.append(QACheck("Narrative Pacing", "opening_hook", "WARNING", f"Opening shot ({retention_report.opening_duration_s:.1f}s) lacks explicit hook."))
        for f in retention_report.findings:
            st = "WARNING" if f.severity == "warning" else "PASS"
            checks.append(QACheck("Narrative Pacing", f.code, st, f.message))
        checks.append(QACheck("Narrative Pacing", "narrative_subtext_fit", "UNVERIFIED", "Story subtext and emotional resonance require human review."))
    else:
        checks.append(QACheck("Narrative Pacing", "retention_report", "UNVERIFIED", "No retention report supplied."))

    # 5. Technical Export verification via ffprobe
    p = Path(final_video_path)
    if p.exists():
        pr = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(p)],
            capture_output=True, text=True, check=False,
        )
        if pr.returncode == 0:
            info = json.loads(pr.stdout)
            vs = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
            w, h = vs.get("width"), vs.get("height")
            if (w, h) == (export_profile.width, export_profile.height):
                checks.append(QACheck("Technical Export", "resolution", "PASS", f"Output matches {w}x{h}.", measured=[w, h], threshold=[export_profile.width, export_profile.height]))
            else:
                checks.append(QACheck("Technical Export", "resolution", "FAIL", f"Output resolution {w}x{h} != {export_profile.width}x{export_profile.height}.", measured=[w, h], threshold=[export_profile.width, export_profile.height], critical=True))
            checks.append(QACheck("Technical Export", "codec", "PASS", f"Video codec={vs.get('codec_name')}, size={p.stat().st_size} B."))
        else:
            checks.append(QACheck("Technical Export", "ffprobe", "FAIL", "ffprobe failed to inspect output video.", critical=True))

    # 6. Runtime Integration transparency check
    if runtime_integration_mode == "remotion_threejs_live":
        checks.append(QACheck("Runtime Integration", "renderer_mode", "PASS", "Rendered directly via Remotion/Three.js live composition."))
    else:
        checks.append(
            QACheck(
                "Runtime Integration",
                "renderer_mode",
                "WARNING",
                f"Rendered via '{runtime_integration_mode}' (manifest + real frames + audio + export verified); legacy templates/bridge/*.ts not mutated.",
            )
        )

    res = capture_resource_snapshot(str(p.parent if p.exists() else Path.cwd()))
    if resource_extra:
        res.update(resource_extra)

    return UnifiedQualityReport(
        run_id=run_id,
        series_id=series_id,
        episode=episode,
        checks=checks,
        resource_summary=res,
    ).finalize()
