"""Character-environment lighting adapter compatible with Phase 2 ``RigPose``.

Leaves ``engine/characters/rig.py`` and legacy ``templates/bridge/`` untouched.
Computes directional shading, rim lighting, ground contact shadow, and local
color adaptation from any ``LightingRig`` and character world position.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

from engine.lighting.types import LightingRig, hex_to_rgb, rgb_to_hex


@dataclass
class CharacterLightResponse:
    """Resolved lighting cues applied to a 2D vector character inside a 3D scene."""

    character_id: str
    world_position: tuple[float, float, float]
    ambient_rgb: tuple[int, int, int]
    ambient_level: float
    shade_dir_x: float  # -1 (shadow on left) .. +1 (shadow on right)
    shade_strength: float  # 0..1
    rim_side: float  # -1 (left edge) .. +1 (right edge)
    rim_color_hex: str
    rim_strength: float  # 0..1
    face_tint_hex: str
    face_tint_strength: float  # 0..1
    contact_shadow_offset_x: float
    contact_shadow_alpha: float
    contact_shadow_blur: float
    dominant_light_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_character_lighting(
    *,
    character_id: str,
    world_position: tuple[float, float, float],
    rig: LightingRig,
) -> CharacterLightResponse:
    """Compute how ``rig`` illuminates a character without altering its rig identity."""
    cx, cy, cz = world_position
    amb_r, amb_g, amb_b = hex_to_rgb(rig.environment_color_hex)
    amb_level = max(0.05, min(1.0, rig.environment_intensity))

    # Blend ambient lights into environment color
    for l in rig.lights_by_kind("ambient"):
        lr, lg, lb = l.effective_rgb()
        w = max(0.0, l.intensity)
        amb_r = int(round(min(255.0, amb_r * 0.6 + lr * 0.4)))
        amb_g = int(round(min(255.0, amb_g * 0.6 + lg * 0.4)))
        amb_b = int(round(min(255.0, amb_b * 0.6 + lb * 0.4)))
        amb_level = min(1.0, amb_level + w * 0.45)

    # Accumulate directional / point / spot contributions at character torso height
    best_id: str | None = None
    best_w = -1.0
    dom_dx = 0.35
    dom_rgb = (amb_r, amb_g, amb_b)
    sum_r = amb_r * amb_level
    sum_g = amb_g * amb_level
    sum_b = amb_b * amb_level
    sum_w = amb_level

    rim_w = 0.0
    rim_side = 1.0
    rim_rgb = (210, 225, 255)
    softness_acc = 0.5
    softness_cnt = 0

    for l in rig.lights:
        if l.kind in ("ambient", "environment"):
            continue
        dx = l.position[0] - cx
        dy = l.position[1] - (cy + 1.0)
        dz = l.position[2] - cz
        dist = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-4

        if l.kind == "directional":
            w = max(0.0, l.intensity)
            eff_dx = l.position[0] - l.target[0]
        else:
            atten = 1.0 / (1.0 + (dist / max(0.8, l.range_m * 0.55)) ** 2)
            w = max(0.0, l.intensity * atten)
            eff_dx = dx

        rgb = l.effective_rgb()
        sum_r += rgb[0] * w
        sum_g += rgb[1] * w
        sum_b += rgb[2] * w
        sum_w += w

        if l.kind == "rim":
            if w >= rim_w:
                rim_w = w
                rim_side = 1.0 if eff_dx >= 0.0 else -1.0
                rim_rgb = rgb
        else:
            if w > best_w:
                best_w = w
                best_id = l.light_id
                dom_dx = max(-1.0, min(1.0, eff_dx / max(1.0, abs(eff_dx)))) if abs(eff_dx) > 0.05 else 0.0
                dom_rgb = rgb
            if l.cast_shadow:
                softness_acc += l.shadow_softness
                softness_cnt += 1

    avg_rgb = (
        int(round(max(0.0, min(255.0, sum_r / max(sum_w, 1e-4))))),
        int(round(max(0.0, min(255.0, sum_g / max(sum_w, 1e-4))))),
        int(round(max(0.0, min(255.0, sum_b / max(sum_w, 1e-4))))),
    )

    # If no explicit rim light exists, derive a subtle rim opposite the dominant shadow side
    if rim_w <= 0.01 and best_w > 0.25:
        rim_w = min(0.45, best_w * 0.25)
        rim_side = 1.0 if dom_dx >= 0.0 else -1.0
        rim_rgb = dom_rgb

    # Shadow falls opposite to the dominant light direction
    shade_dir_x = -dom_dx
    shade_strength = max(0.10, min(0.85, (best_w / max(best_w + amb_level, 1e-4)) * 0.78))
    softness = (softness_acc / softness_cnt) if softness_cnt else 0.55

    # Ground contact shadow softens & fades slightly in dimmer ambient scenes
    cs_offset = round(shade_dir_x * 16.0, 2)
    cs_alpha = round(max(0.18, min(0.62, 0.22 + shade_strength * 0.42)), 3)
    cs_blur = round(6.0 + softness * 16.0, 2)

    return CharacterLightResponse(
        character_id=character_id,
        world_position=world_position,
        ambient_rgb=(amb_r, amb_g, amb_b),
        ambient_level=round(amb_level, 3),
        shade_dir_x=round(shade_dir_x, 3),
        shade_strength=round(shade_strength, 3),
        rim_side=round(rim_side, 3),
        rim_color_hex=rgb_to_hex(rim_rgb),
        rim_strength=round(max(0.0, min(1.0, rim_w * 0.75)), 3),
        face_tint_hex=rgb_to_hex(avg_rgb),
        face_tint_strength=round(max(0.08, min(0.55, 0.12 + (1.0 - amb_level) * 0.32)), 3),
        contact_shadow_offset_x=cs_offset,
        contact_shadow_alpha=cs_alpha,
        contact_shadow_blur=cs_blur,
        dominant_light_id=best_id,
    )
