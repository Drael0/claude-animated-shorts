"""Configurable social-media vertical export profiles and safe ffmpeg export (Phase 6)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class SafeAreaSpec:
    """Fractional UI overlay and subtitle safe margins (0..1 of frame)."""

    top_fraction: float = 0.12
    bottom_fraction: float = 0.18
    left_fraction: float = 0.06
    right_fraction: float = 0.14  # accounts for right-side action buttons on vertical feeds

    def to_pixels(self, width: int, height: int) -> dict[str, int]:
        return {
            "x0": int(round(width * self.left_fraction)),
            "x1": int(round(width * (1.0 - self.right_fraction))),
            "y0": int(round(height * self.top_fraction)),
            "y1": int(round(height * (1.0 - self.bottom_fraction))),
        }


@dataclass
class ExportProfile:
    """Platform-specific vertical video export profile (9:16 default)."""

    profile_id: str
    name: str
    width: int = 1080
    height: int = 1920
    fps: int = 30
    aspect_ratio: str = "9:16"
    video_codec: str = "libx264"
    video_bitrate: str = "10M"
    pixel_format: str = "yuv420p"
    audio_codec: str = "aac"
    audio_bitrate: str = "192k"
    target_lufs: float = -14.0
    max_true_peak_dbtp: float = -1.0
    subtitle_safe_area: SafeAreaSpec = field(default_factory=SafeAreaSpec)
    ui_overlay_notes: str = ""

    def with_resolution(self, width: int, height: int) -> "ExportProfile":
        """Return a copy scaled to another vertical resolution (e.g. 1440x2560 2K)."""
        d = asdict(self)
        d["width"] = int(width)
        d["height"] = int(height)
        d["subtitle_safe_area"] = SafeAreaSpec(**d["subtitle_safe_area"])
        if width >= 1440:
            d["video_bitrate"] = "18M"
        return ExportProfile(**d)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["subtitle_safe_pixels"] = self.subtitle_safe_area.to_pixels(self.width, self.height)
        return d


_PROFILE_REGISTRY: dict[str, ExportProfile] = {}


def register_export_profile(profile: ExportProfile) -> None:
    _PROFILE_REGISTRY[profile.profile_id] = profile


def get_export_profile(profile_id: str) -> ExportProfile:
    if profile_id not in _PROFILE_REGISTRY:
        raise KeyError(f"Unknown export profile: {profile_id!r}. Available: {sorted(_PROFILE_REGISTRY)}")
    return _PROFILE_REGISTRY[profile_id]


def list_export_profiles() -> list[ExportProfile]:
    return [_PROFILE_REGISTRY[k] for k in sorted(_PROFILE_REGISTRY)]


register_export_profile(
    ExportProfile(
        profile_id="youtube_shorts",
        name="YouTube Shorts",
        width=1080,
        height=1920,
        fps=30,
        video_bitrate="12M",
        audio_bitrate="192k",
        target_lufs=-14.0,
        max_true_peak_dbtp=-1.0,
        subtitle_safe_area=SafeAreaSpec(top_fraction=0.12, bottom_fraction=0.20, left_fraction=0.06, right_fraction=0.14),
        ui_overlay_notes="Title/channel strip along bottom 20%; like/comment rail on right 14%.",
    )
)

register_export_profile(
    ExportProfile(
        profile_id="tiktok",
        name="TikTok",
        width=1080,
        height=1920,
        fps=30,
        video_bitrate="10M",
        audio_bitrate="192k",
        target_lufs=-14.5,
        max_true_peak_dbtp=-1.0,
        subtitle_safe_area=SafeAreaSpec(top_fraction=0.11, bottom_fraction=0.24, left_fraction=0.06, right_fraction=0.17),
        ui_overlay_notes="Dense bottom caption/music bar and taller right-side action rail.",
    )
)

register_export_profile(
    ExportProfile(
        profile_id="instagram_reels",
        name="Instagram Reels",
        width=1080,
        height=1920,
        fps=30,
        video_bitrate="9M",
        audio_bitrate="160k",
        target_lufs=-15.0,
        max_true_peak_dbtp=-1.0,
        subtitle_safe_area=SafeAreaSpec(top_fraction=0.13, bottom_fraction=0.22, left_fraction=0.06, right_fraction=0.14),
        ui_overlay_notes="Keep faces and key captions inside central 4:5 crop preview zone.",
    )
)

register_export_profile(
    ExportProfile(
        profile_id="generic_vertical",
        name="Generic Vertical Video (9:16)",
        width=1080,
        height=1920,
        fps=30,
        video_bitrate="14M",
        audio_bitrate="256k",
        target_lufs=-15.0,
        max_true_peak_dbtp=-1.0,
        subtitle_safe_area=SafeAreaSpec(top_fraction=0.10, bottom_fraction=0.16, left_fraction=0.06, right_fraction=0.06),
        ui_overlay_notes="Minimal platform margins; archival master quality.",
    )
)


# ---------------------------------------------------------------- disk & temp safety helpers
def check_disk_space(target_dir: str | os.PathLike[str], min_free_gb: float = 2.0) -> dict[str, Any]:
    """Check free disk space before writing large exports (never deletes existing files)."""
    p = Path(target_dir)
    probe = p if p.exists() else p.parent
    usage = shutil.disk_usage(str(probe))
    free_gb = usage.free / (1024 ** 3)
    return {
        "path": str(probe),
        "free_gb": round(free_gb, 2),
        "min_free_gb": min_free_gb,
        "ok": free_gb >= min_free_gb,
    }


def resolve_temp_dir(fallback: str | os.PathLike[str]) -> Path:
    """Respect ``REMOTION_TMP`` if set, creating safely without deleting existing data."""
    env_tmp = os.environ.get("REMOTION_TMP", "").strip()
    out = Path(env_tmp) if env_tmp else Path(fallback)
    out.mkdir(parents=True, exist_ok=True)
    return out


def export_video_for_platform(
    *,
    input_video: str | os.PathLike[str],
    output_video: str | os.PathLike[str],
    profile: ExportProfile | str,
    input_audio: str | os.PathLike[str] | None = None,
    min_free_gb: float = 1.0,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Transcode video (+ optional audio) to match ``ExportProfile`` and probe output."""
    prof = get_export_profile(profile) if isinstance(profile, str) else profile
    out_p = Path(output_video)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    if out_p.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite existing output: {out_p}")

    disk = check_disk_space(out_p.parent, min_free_gb=min_free_gb)
    if not disk["ok"]:
        raise RuntimeError(f"Insufficient disk space ({disk['free_gb']} GB free < {min_free_gb} GB)")

    cmd = ["ffmpeg", "-hide_banner", "-v", "error"]
    if overwrite:
        cmd.append("-y")
    else:
        cmd.append("-n")
    cmd += ["-i", str(input_video)]
    if input_audio is not None:
        cmd += ["-i", str(input_audio)]

    vf = f"scale={prof.width}:{prof.height}:force_original_aspect_ratio=decrease,pad={prof.width}:{prof.height}:(ow-iw)/2:(oh-ih)/2,fps={prof.fps}"
    cmd += [
        "-vf", vf,
        "-c:v", prof.video_codec,
        "-b:v", prof.video_bitrate,
        "-pix_fmt", prof.pixel_format,
        "-movflags", "+faststart",
    ]
    if input_audio is not None:
        cmd += ["-c:a", prof.audio_codec, "-b:a", prof.audio_bitrate, "-shortest"]
    else:
        cmd += ["-c:a", "copy"]
    cmd.append(str(out_p))

    subprocess.run(cmd, check=True)

    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_streams", "-show_format", str(out_p),
        ],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(probe.stdout)
    v_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    return {
        "profile_id": prof.profile_id,
        "output_path": str(out_p),
        "size_bytes": out_p.stat().st_size,
        "width": v_stream.get("width"),
        "height": v_stream.get("height"),
        "codec": v_stream.get("codec_name"),
        "audio_codec": a_stream.get("codec_name") if a_stream else None,
        "duration_s": float(info.get("format", {}).get("duration", 0.0)),
        "disk_check": disk,
    }
