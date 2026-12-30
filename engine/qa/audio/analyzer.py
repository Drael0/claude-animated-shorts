"""Audio QA engine reusing Phase 4 ``ffmpeg ebur128`` checks (Phase 7)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

from engine.audio.adapter import SR, ffmpeg_ebur128, load_audio_mono
from engine.qa.types import QACheck


def analyze_audio_file(
    media_path: str | Path,
    *,
    target_lufs: float = -14.0,
    lufs_tolerance_lu: float = 1.5,
    max_true_peak_dbtp: float = -1.0,
    foley_suppressed_duplicates: int = 0,
    single_narrator_enforced: bool = True,
) -> list[QACheck]:
    """Run objective loudness, clipping, peak, and silence checks on audio/video."""
    checks: list[QACheck] = []
    p = Path(media_path)
    if not p.exists():
        checks.append(QACheck("Audio Quality", "media_exists", "FAIL", f"Audio/video file not found: {p}", critical=True))
        return checks

    # Verify audio stream exists via ffprobe
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name", "-of", "default=noprint_wrappers=1:nokey=1", str(p)],
        capture_output=True, text=True, check=False,
    )
    if not probe.stdout.strip():
        checks.append(QACheck("Audio Quality", "audio_stream_present", "FAIL", "No audio stream present in final file.", critical=True))
        return checks
    checks.append(QACheck("Audio Quality", "audio_stream_present", "PASS", f"Audio stream present ({probe.stdout.strip()})."))

    ebur = ffmpeg_ebur128(p)
    il = ebur.get("integrated_lufs")
    tp = ebur.get("true_peak_dbtp")
    lra = ebur.get("lra_lu")

    if il is None:
        checks.append(QACheck("Audio Quality", "integrated_lufs", "UNVERIFIED", "ffmpeg ebur128 did not return integrated LUFS."))
    elif abs(il - target_lufs) <= lufs_tolerance_lu:
        checks.append(QACheck("Audio Quality", "integrated_lufs", "PASS", f"Integrated loudness {il:.1f} LUFS within target {target_lufs:.1f} ± {lufs_tolerance_lu:.1f}.", measured=il, threshold=target_lufs))
    else:
        checks.append(QACheck("Audio Quality", "integrated_lufs", "WARNING", f"Integrated loudness {il:.1f} LUFS deviates from target {target_lufs:.1f}.", measured=il, threshold=target_lufs))

    if tp is None:
        checks.append(QACheck("Audio Quality", "true_peak", "UNVERIFIED", "ffmpeg ebur128 did not return true peak."))
    elif tp <= max_true_peak_dbtp + 0.15:
        checks.append(QACheck("Audio Quality", "true_peak", "PASS", f"True peak {tp:.2f} dBTP within limit {max_true_peak_dbtp:.1f}.", measured=tp, threshold=max_true_peak_dbtp))
    elif tp > 0.0:
        checks.append(QACheck("Audio Quality", "true_peak", "FAIL", f"True peak clipping detected ({tp:.2f} dBTP > 0 dBFS).", measured=tp, threshold=max_true_peak_dbtp, critical=True))
    else:
        checks.append(QACheck("Audio Quality", "true_peak", "WARNING", f"True peak {tp:.2f} dBTP exceeds limit {max_true_peak_dbtp:.1f}.", measured=tp, threshold=max_true_peak_dbtp))

    if lra is not None:
        checks.append(QACheck("Audio Quality", "loudness_range", "PASS", f"LRA measured at {lra:.1f} LU.", measured=lra))

    # Decode mono samples for clipping & unexpected silence checks
    mono = load_audio_mono(p, target_sr=SR)
    if len(mono) > 0:
        clipped_samples = int(np.sum(np.abs(mono) >= 0.998))
        if clipped_samples > 0:
            checks.append(QACheck("Audio Quality", "clipping", "FAIL", f"Detected {clipped_samples} hard-clipped sample(s).", measured=clipped_samples, threshold=0, critical=True))
        else:
            checks.append(QACheck("Audio Quality", "clipping", "PASS", "Zero hard-clipped samples.", measured=0, threshold=0))

        rms = float(np.sqrt(np.mean(mono * mono)))
        if rms < 1e-4:
            checks.append(QACheck("Audio Quality", "silence_check", "FAIL", "Audio track is effectively silent.", measured=round(rms, 6), critical=True))
        else:
            checks.append(QACheck("Audio Quality", "silence_check", "PASS", f"Audio energy active (RMS {rms:.4f}).", measured=round(rms, 4)))

    checks.append(
        QACheck(
            "Audio Quality",
            "single_narrator_policy",
            "PASS" if single_narrator_enforced else "WARNING",
            "Single-narrator policy enforced." if single_narrator_enforced else "Single-narrator policy disabled.",
        )
    )
    if foley_suppressed_duplicates > 0:
        checks.append(QACheck("Audio Quality", "foley_dedup", "PASS", f"Suppressed {foley_suppressed_duplicates} duplicate Foley hit(s).", measured=foley_suppressed_duplicates))

    checks.append(QACheck("Audio Quality", "narrator_intelligibility_subjective", "UNVERIFIED", "Perceptual speech intelligibility and Foley-emotion balance require human listening."))
    return checks
