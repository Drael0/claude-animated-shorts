"""Reusable 2.5D cartoon look specification & contact-sheet QA command builder."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List


@dataclass(frozen=True)
class Look25DProfile:
    name: str
    ink_color: str
    lit_outline_ratio: float
    heavy_outline_ratio: float
    bg_color: str
    fog_color: str
    fog_density: float
    exposure: float
    bloom_strength: float
    bloom_radius: float
    bloom_threshold: float
    dof_blur: float
    rain_enabled: bool = False
    wet_puddles: bool = False
    dust_enabled: bool = True

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


WARM_DAYLIGHT_25D = Look25DProfile(
    name="warm_daylight",
    ink_color="#43291c",
    lit_outline_ratio=0.018,
    heavy_outline_ratio=0.058,
    bg_color="#e9dcc4",
    fog_color="#eadbc0",
    fog_density=0.012,
    exposure=0.92,
    bloom_strength=0.28,
    bloom_radius=0.45,
    bloom_threshold=0.95,
    dof_blur=6.0,
)

NIGHT_SUSPENSE_25D = Look25DProfile(
    name="night_suspense",
    ink_color="#2b1e1a",
    lit_outline_ratio=0.020,
    heavy_outline_ratio=0.062,
    bg_color="#141a33",
    fog_color="#1d2546",
    fog_density=0.045,
    exposure=0.88,
    bloom_strength=0.34,
    bloom_radius=0.50,
    bloom_threshold=0.88,
    dof_blur=6.8,
    wet_puddles=True,
)

COLD_MYSTERY_25D = Look25DProfile(
    name="cold_mystery",
    ink_color="#211824",
    lit_outline_ratio=0.019,
    heavy_outline_ratio=0.060,
    bg_color="#19212a",
    fog_color="#23303d",
    fog_density=0.032,
    exposure=0.90,
    bloom_strength=0.30,
    bloom_radius=0.48,
    bloom_threshold=0.90,
    dof_blur=6.2,
)

_PRESETS: Dict[str, Look25DProfile] = {
    p.name: p for p in (WARM_DAYLIGHT_25D, NIGHT_SUSPENSE_25D, COLD_MYSTERY_25D)
}


def get_look25d_preset(name: str) -> Look25DProfile:
    if name not in _PRESETS:
        raise KeyError(f"Unknown Look25DProfile preset: {name}. Available: {sorted(_PRESETS)}")
    return _PRESETS[name]


def build_contact_sheet_command(
    input_mp4: str,
    output_png: str,
    fps: float = 0.5,
    width: int = 360,
    cols: int = 5,
    rows: int = 4,
) -> List[str]:
    """Build deterministic FFmpeg tile contact-sheet command for closed-loop visual QA."""
    vf = f"fps={fps},scale={width}:-1,tile={cols}x{rows}:padding=4:margin=8:color=white"
    return ["ffmpeg", "-y", "-i", input_mp4, "-vf", vf, "-frames:v", "1", output_png]
