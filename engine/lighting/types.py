"""Story-independent lighting primitives and budgets for Phase 5.

Zero external dependencies (Python stdlib only) so lighting specs can be
serialized directly to JSON and consumed by Python previews, Canvas/WebGL
renderers, or Remotion/Three.js scenes.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

LightKind = Literal["directional", "ambient", "point", "spot", "rim", "environment"]
QualityTier = Literal["preview", "balanced", "final"]


def kelvin_to_rgb(kelvin: float) -> tuple[int, int, int]:
    """Approximate correlated color temperature (1500K..12000K) as 8-bit RGB."""
    temp = max(1500.0, min(12000.0, float(kelvin))) / 100.0
    if temp <= 66.0:
        r = 255.0
        g = 99.4708025861 * math.log(max(temp, 1.0)) - 161.1195681661
        b = 0.0 if temp <= 19.0 else 138.5177312231 * math.log(temp - 10.0) - 305.0447927307
    else:
        r = 329.698727446 * ((temp - 60.0) ** -0.1332047592)
        g = 288.1221695283 * ((temp - 60.0) ** -0.0755148492)
        b = 255.0
    return (
        int(round(max(0.0, min(255.0, r)))),
        int(round(max(0.0, min(255.0, g)))),
        int(round(max(0.0, min(255.0, b)))),
    )


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return f"#{max(0, min(255, rgb[0])):02x}{max(0, min(255, rgb[1])):02x}{max(0, min(255, rgb[2])):02x}"


def hex_to_rgb(color_hex: str) -> tuple[int, int, int]:
    h = color_hex.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6:
        return (255, 255, 255)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


@dataclass
class LightSource:
    """Physical or stylized light source optionally anchored to a scene object."""

    light_id: str
    kind: LightKind
    color_hex: str = "#ffffff"
    color_temp_k: float = 5500.0
    intensity: float = 1.0
    position: tuple[float, float, float] = (0.0, 3.0, 2.0)
    target: tuple[float, float, float] = (0.0, 0.0, 0.0)
    range_m: float = 10.0
    spot_angle_deg: float = 42.0
    spot_penumbra: float = 0.45
    cast_shadow: bool = False
    shadow_softness: float = 0.5  # 0 (hard) .. 1 (very soft)
    shadow_map_size: int = 1024
    attached_object_id: str | None = None
    bounce_strength: float = 0.15  # indirect spill onto nearby surfaces

    def effective_rgb(self) -> tuple[int, int, int]:
        """Blend explicit ``color_hex`` tint with Kelvin temperature."""
        t_rgb = kelvin_to_rgb(self.color_temp_k)
        c_rgb = hex_to_rgb(self.color_hex)
        return (
            int(round((t_rgb[0] * c_rgb[0]) / 255.0)),
            int(round((t_rgb[1] * c_rgb[1]) / 255.0)),
            int(round((t_rgb[2] * c_rgb[2]) / 255.0)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LightSource":
        d = dict(data)
        d["position"] = tuple(d.get("position", (0.0, 3.0, 2.0)))
        d["target"] = tuple(d.get("target", (0.0, 0.0, 0.0)))
        return cls(**d)


@dataclass
class ExposureSettings:
    """Global camera exposure and tonal contrast controls."""

    exposure_ev: float = 0.0
    contrast: float = 1.0
    highlights: float = 0.0  # -1..+1
    shadows: float = 0.0  # -1..+1
    white_balance_k: float = 5500.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExposureSettings":
        return cls(**data)


@dataclass
class ShadowQualityBudget:
    """Hardware-aware shadow and light budget (RTX 4070 Laptop 8 GB VRAM / 32 GB RAM)."""

    tier: QualityTier = "balanced"
    max_shadow_lights: int = 2
    max_shadow_map_size: int = 1024
    allow_soft_shadows: bool = True
    allow_volumetrics: bool = True
    allow_film_grain: bool = True
    resolution_scale: float = 1.0

    @classmethod
    def for_tier(cls, tier: QualityTier) -> "ShadowQualityBudget":
        if tier == "preview":
            return cls(
                tier="preview",
                max_shadow_lights=1,
                max_shadow_map_size=512,
                allow_soft_shadows=False,
                allow_volumetrics=False,
                allow_film_grain=False,
                resolution_scale=0.5,
            )
        if tier == "final":
            return cls(
                tier="final",
                max_shadow_lights=3,
                max_shadow_map_size=2048,
                allow_soft_shadows=True,
                allow_volumetrics=True,
                allow_film_grain=True,
                resolution_scale=1.0,
            )
        return cls(tier="balanced")

    def estimate_shadow_vram_mb(self, active_shadow_lights: int) -> float:
        """Rough 32-bit depth map VRAM estimate in megabytes."""
        count = min(max(0, active_shadow_lights), self.max_shadow_lights)
        px = self.max_shadow_map_size * self.max_shadow_map_size
        return round((count * px * 4.0) / (1024.0 * 1024.0), 2)


@dataclass
class LightingRig:
    """Complete lighting configuration for a shot or scene."""

    rig_id: str
    lights: list[LightSource] = field(default_factory=list)
    exposure: ExposureSettings = field(default_factory=ExposureSettings)
    environment_intensity: float = 0.35
    environment_color_hex: str = "#8ea4c8"
    notes: str = ""

    def lights_by_kind(self, kind: LightKind) -> list[LightSource]:
        return [l for l in self.lights if l.kind == kind]

    def attached_lights(self, object_id: str) -> list[LightSource]:
        return [l for l in self.lights if l.attached_object_id == object_id]

    def resolve_for_budget(self, budget: ShadowQualityBudget) -> "LightingRig":
        """Return a budget-clamped copy without mutating the original rig."""
        shadow_used = 0
        out_lights: list[LightSource] = []
        # Prioritize highest-intensity shadow casters first
        for l in sorted(self.lights, key=lambda item: (not item.cast_shadow, -item.intensity)):
            cast = l.cast_shadow
            s_size = min(l.shadow_map_size, budget.max_shadow_map_size)
            soft = l.shadow_softness if budget.allow_soft_shadows else 0.0
            if cast:
                if shadow_used >= budget.max_shadow_lights:
                    cast = False
                else:
                    shadow_used += 1
            out_lights.append(
                LightSource(
                    light_id=l.light_id,
                    kind=l.kind,
                    color_hex=l.color_hex,
                    color_temp_k=l.color_temp_k,
                    intensity=l.intensity,
                    position=l.position,
                    target=l.target,
                    range_m=l.range_m,
                    spot_angle_deg=l.spot_angle_deg,
                    spot_penumbra=l.spot_penumbra,
                    cast_shadow=cast,
                    shadow_softness=soft,
                    shadow_map_size=s_size,
                    attached_object_id=l.attached_object_id,
                    bounce_strength=l.bounce_strength,
                )
            )
        return LightingRig(
            rig_id=f"{self.rig_id}:{budget.tier}",
            lights=out_lights,
            exposure=ExposureSettings(**self.exposure.to_dict()),
            environment_intensity=self.environment_intensity,
            environment_color_hex=self.environment_color_hex,
            notes=self.notes,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "rig_id": self.rig_id,
            "lights": [l.to_dict() for l in self.lights],
            "exposure": self.exposure.to_dict(),
            "environment_intensity": self.environment_intensity,
            "environment_color_hex": self.environment_color_hex,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LightingRig":
        return cls(
            rig_id=data["rig_id"],
            lights=[LightSource.from_dict(x) for x in data.get("lights", [])],
            exposure=ExposureSettings.from_dict(data.get("exposure", {})),
            environment_intensity=float(data.get("environment_intensity", 0.35)),
            environment_color_hex=data.get("environment_color_hex", "#8ea4c8"),
            notes=data.get("notes", ""),
        )


def attach_object_light(
    rig: LightingRig,
    *,
    object_id: str,
    object_kind: str,
    position: tuple[float, float, float],
    target: tuple[float, float, float] | None = None,
    intensity_scale: float = 1.0,
) -> LightSource:
    """Create a physically motivated light source attached to a real scene object.

    Supports generic object kinds such as ``street_lamp``, ``tv_screen``,
    ``elevator_light``, ``door_crack``, ``phone_screen``, ``desk_lamp``.
    """
    k = object_kind.strip().lower()
    if k in ("street_lamp", "streetlamp", "lamp_post"):
        src = LightSource(
            light_id=f"{object_id}_light",
            kind="spot",
            color_hex="#ffe1ad",
            color_temp_k=3200.0,
            intensity=2.1 * intensity_scale,
            position=position,
            target=target or (position[0], 0.0, position[2]),
            range_m=9.0,
            spot_angle_deg=52.0,
            spot_penumbra=0.6,
            cast_shadow=True,
            shadow_softness=0.55,
            attached_object_id=object_id,
            bounce_strength=0.28,
        )
    elif k in ("tv_screen", "tv", "monitor"):
        src = LightSource(
            light_id=f"{object_id}_light",
            kind="point",
            color_hex="#9ecbff",
            color_temp_k=7800.0,
            intensity=1.15 * intensity_scale,
            position=position,
            range_m=4.5,
            cast_shadow=False,
            attached_object_id=object_id,
            bounce_strength=0.45,
        )
    elif k in ("elevator_light", "elevator", "overhead_fluorescent"):
        src = LightSource(
            light_id=f"{object_id}_light",
            kind="point",
            color_hex="#dff0ea",
            color_temp_k=5800.0,
            intensity=1.45 * intensity_scale,
            position=position,
            range_m=5.0,
            cast_shadow=True,
            shadow_softness=0.65,
            attached_object_id=object_id,
            bounce_strength=0.35,
        )
    elif k in ("door_crack", "door_gap", "doorway"):
        src = LightSource(
            light_id=f"{object_id}_light",
            kind="spot",
            color_hex="#b7dcff",
            color_temp_k=7400.0,
            intensity=1.9 * intensity_scale,
            position=position,
            target=target or (position[0], 0.2, position[2] + 3.0),
            range_m=7.5,
            spot_angle_deg=34.0,
            spot_penumbra=0.72,
            cast_shadow=True,
            shadow_softness=0.60,
            attached_object_id=object_id,
            bounce_strength=0.38,
        )
    elif k in ("phone_screen", "phone", "smartphone"):
        src = LightSource(
            light_id=f"{object_id}_light",
            kind="point",
            color_hex="#8ec6ff",
            color_temp_k=8200.0,
            intensity=0.95 * intensity_scale,
            position=position,
            range_m=2.2,
            cast_shadow=False,
            attached_object_id=object_id,
            bounce_strength=0.52,
        )
    else:
        src = LightSource(
            light_id=f"{object_id}_light",
            kind="point",
            color_hex="#ffdca8",
            color_temp_k=3600.0,
            intensity=1.0 * intensity_scale,
            position=position,
            range_m=4.0,
            cast_shadow=False,
            attached_object_id=object_id,
            bounce_strength=0.25,
        )
    rig.lights.append(src)
    return src
