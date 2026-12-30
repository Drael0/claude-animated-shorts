"""Visual QA engine analyzing real video frames and scene metadata (Phase 7)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from engine.captions.core import CaptionTrack, validate_safe_area
from engine.qa.types import QACheck


def _sample_video_frames(video_path: str | Path, max_frames: int = 24, thumb_w: int = 160) -> list[np.ndarray]:
    """Decode sampled RGB frames from ``video_path`` via ffmpeg rawvideo pipe."""
    p = str(video_path)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,nb_frames,duration", "-of", "default=noprint_wrappers=1:nokey=1", p],
        capture_output=True, text=True, check=True,
    )
    vals = [x.strip() for x in probe.stdout.splitlines() if x.strip()]
    src_w = int(vals[0]) if len(vals) >= 1 else 480
    src_h = int(vals[1]) if len(vals) >= 2 else 854
    thumb_h = max(2, int(round(src_h * (thumb_w / max(src_w, 1)))))
    if thumb_h % 2 == 1:
        thumb_h += 1

    # Sample ~2 fps capped at max_frames
    cmd = [
        "ffmpeg", "-v", "error", "-i", p,
        "-vf", f"fps=2,scale={thumb_w}:{thumb_h}",
        "-frames:v", str(max_frames),
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    fb = thumb_w * thumb_h * 3
    frames: list[np.ndarray] = []
    data = proc.stdout
    for off in range(0, len(data) - fb + 1, fb):
        arr = np.frombuffer(data[off : off + fb], dtype=np.uint8).reshape((thumb_h, thumb_w, 3))
        frames.append(arr)
    return frames


def analyze_visual_video(
    video_path: str | Path,
    *,
    caption_track: CaptionTrack | None = None,
    frame_size: tuple[int, int] = (1080, 1920),
    black_luma_threshold: float = 8.0,
    shadow_crush_fraction_warn: float = 0.72,
    abrupt_jump_threshold: float = 95.0,
) -> list[QACheck]:
    """Run measurable frame-level visual checks on a rendered video."""
    checks: list[QACheck] = []
    p = Path(video_path)
    if not p.exists():
        checks.append(QACheck("Visual Quality", "video_exists", "FAIL", f"Video not found: {p}", critical=True))
        return checks

    frames = _sample_video_frames(p)
    if not frames:
        checks.append(QACheck("Visual Quality", "frames_decoded", "FAIL", "No video frames could be decoded.", critical=True))
        return checks

    lumas = [0.299 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 2] for f in frames]
    mean_lumas = [float(l.mean()) for l in lumas]
    black_count = sum(1 for m in mean_lumas if m < black_luma_threshold)
    if black_count == len(frames):
        checks.append(QACheck("Visual Quality", "black_frames", "FAIL", f"All {len(frames)} sampled frames are black/blank.", measured=black_count, threshold=0, critical=True))
    elif black_count > 0:
        checks.append(QACheck("Visual Quality", "black_frames", "WARNING", f"{black_count}/{len(frames)} sampled frames are very dark/black.", measured=black_count, threshold=0))
    else:
        checks.append(QACheck("Visual Quality", "black_frames", "PASS", f"No black/blank frames among {len(frames)} samples.", measured=0, threshold=0))

    # Shadow crush check (fraction of pixels <= 10/255 luma)
    crush_ratios = [float((l <= 10.0).mean()) for l in lumas]
    max_crush = max(crush_ratios)
    if max_crush > 0.92:
        checks.append(QACheck("Visual Quality", "shadow_crush", "FAIL", f"Severe shadow crush ({max_crush*100:.1f}% near-black pixels).", measured=round(max_crush, 3), threshold=0.92))
    elif max_crush > shadow_crush_fraction_warn:
        checks.append(QACheck("Visual Quality", "shadow_crush", "WARNING", f"Elevated shadow crush ({max_crush*100:.1f}% near-black pixels).", measured=round(max_crush, 3), threshold=shadow_crush_fraction_warn))
    else:
        checks.append(QACheck("Visual Quality", "shadow_crush", "PASS", f"Shadow detail preserved (max crush {max_crush*100:.1f}%).", measured=round(max_crush, 3), threshold=shadow_crush_fraction_warn))

    # Abrupt frame jump check
    max_jump = 0.0
    for a, b in zip(lumas, lumas[1:]):
        diff = float(np.mean(np.abs(a - b)))
        max_jump = max(max_jump, diff)
    if max_jump > abrupt_jump_threshold:
        checks.append(QACheck("Visual Quality", "abrupt_jumps", "WARNING", f"Large frame-to-frame luma jump detected ({max_jump:.1f}).", measured=round(max_jump, 1), threshold=abrupt_jump_threshold))
    else:
        checks.append(QACheck("Visual Quality", "abrupt_jumps", "PASS", f"No abnormal frame jumps (max delta {max_jump:.1f}).", measured=round(max_jump, 1), threshold=abrupt_jump_threshold))

    # Repeated consecutive identical frames (beyond static hold)
    near_identical = 0
    for a, b in zip(lumas, lumas[1:]):
        if float(np.mean(np.abs(a - b))) < 0.25:
            near_identical += 1
    if near_identical >= max(4, len(frames) // 2):
        checks.append(QACheck("Visual Quality", "frozen_visuals", "WARNING", f"{near_identical} near-identical consecutive samples detected.", measured=near_identical))
    else:
        checks.append(QACheck("Visual Quality", "frozen_visuals", "PASS", f"Visual progression active ({near_identical} near-identical pairs).", measured=near_identical))

    # Caption safe area check
    if caption_track is not None and caption_track.enabled:
        sa = validate_safe_area(caption_track.style, frame_size[0], frame_size[1])
        if sa["safe"]:
            checks.append(QACheck("Caption Quality", "safe_area", "PASS", f"Captions fit within mobile safe area for {frame_size[0]}x{frame_size[1]}.", measured=sa["anchor_y"], threshold=sa["bottom_limit_y"]))
        else:
            checks.append(QACheck("Caption Quality", "safe_area", "FAIL", f"Captions violate mobile safe area for {frame_size[0]}x{frame_size[1]}.", measured=sa["anchor_y"], threshold=sa["bottom_limit_y"], critical=True))
    elif caption_track is not None:
        checks.append(QACheck("Caption Quality", "safe_area", "PASS", "Captions explicitly disabled for this episode."))

    # Honestly mark perceptual checks that require human vision / ML detector
    checks.append(QACheck("Visual Quality", "character_anatomy_subjective", "UNVERIFIED", "Perceptual anatomy quality, puppet-slide feel, and visual appeal require human review."))
    checks.append(QACheck("Visual Quality", "object_visual_semantics", "UNVERIFIED", "Pixel-level prop disappearance/semantic match with narration requires human or vision-model inspection."))
    return checks
