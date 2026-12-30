"""Story-independent atmosphere and post-processing primitives (Phase 5)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ColorGrade:
    """Three-way color grading and global tonal adjustments."""

    shadows_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0)
    midtones_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0)
    highlights_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0)
    saturation: float = 1.0
    temperature_shift: float = 0.0  # -1 (cool) .. +1 (warm)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ColorGrade":
        d = dict(data)
        for k in ("shadows_rgb", "midtones_rgb", "highlights_rgb"):
            if k in d:
                d[k] = tuple(d[k])
        return cls(**d)


@dataclass
class AtmosphereState:
    """Selectable, intensity-scalable atmospheric effects for a single shot.

    Not every effect is enabled in every scene; defaults stay clean and minimal
    so the 2D vector aesthetic remains crisp.
    """

    fog_density: float = 0.0  # 0..1
    fog_color_hex: str = "#8fa0b5"
    volumetric_strength: float = 0.0  # 0..1
    depth_haze: float = 0.0  # 0..1
    ambient_particles: float = 0.0  # 0..1
    dust_density: float = 0.0  # 0..1
    rain_intensity: float = 0.0  # 0..1
    wet_surface_reflectivity: float = 0.0  # 0..1
    smoke_density: float = 0.0  # 0..1
    mist_density: float = 0.0  # 0..1
    vignette_strength: float = 0.0  # 0..1
    film_grain_strength: float = 0.0  # 0..1
    atmospheric_depth_scale: float = 1.0
    color_grade: ColorGrade = field(default_factory=ColorGrade)

    def active_effects(self) -> list[str]:
        """Return names of atmospheric effects with intensity > 0.01."""
        checks = {
            "fog": self.fog_density,
            "volumetric": self.volumetric_strength,
            "depth_haze": self.depth_haze,
            "ambient_particles": self.ambient_particles,
            "dust": self.dust_density,
            "rain": self.rain_intensity,
            "wet_surfaces": self.wet_surface_reflectivity,
            "smoke": self.smoke_density,
            "mist": self.mist_density,
            "vignette": self.vignette_strength,
            "film_grain": self.film_grain_strength,
        }
        return [name for name, val in checks.items() if val > 0.01]

    def resolve_for_preview(self, *, allow_volumetrics: bool, allow_film_grain: bool) -> "AtmosphereState":
        """Clamp expensive effects down for low-resolution preview budgets."""
        d = self.to_dict()
        if not allow_volumetrics:
            d["volumetric_strength"] = 0.0
            d["smoke_density"] = min(d["smoke_density"], 0.25)
        if not allow_film_grain:
            d["film_grain_strength"] = 0.0
        return AtmosphereState.from_dict(d)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["color_grade"] = self.color_grade.to_dict()
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AtmosphereState":
        d = dict(data)
        cg = d.get("color_grade")
        if isinstance(cg, dict):
            d["color_grade"] = ColorGrade.from_dict(cg)
        elif cg is None:
            d["color_grade"] = ColorGrade()
        return cls(**d)
