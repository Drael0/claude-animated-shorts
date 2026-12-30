"""
Canonical V4 Render Layer Stack (L0-L8), Scene Blueprint & Chronology Guard.

Reusable across ALL future stories/episodes to prevent:
  - Characters clipping behind furniture cushions or floating over closing doors
  - Inconsistent front vs. side corridor props (shared `scene_blueprint`)
  - Premature flash-forward shots of unvisited locations
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

# Strict ascending Z-index layer contract
RENDER_LAYERS: List[str] = [
    "L0_SKY_BG",
    "L1_ROOM_SHELL",
    "L2_FURNITURE_BACK",
    "L3_GROUND_SHADOWS",
    "L4_CHARACTERS",
    "L5_FURNITURE_FRONT",
    "L6_FOREGROUND_DOORS",
    "L7_LIGHTING_FX",
    "L8_DIEGETIC_UI_AND_SUBTITLES",
]

LAYER_INDEX: Dict[str, int] = {name: idx for idx, name in enumerate(RENDER_LAYERS)}


@dataclass
class SceneBlueprint:
    """Shared architectural spec consumed by BOTH front and side camera angles."""
    location_id: str
    floor_type: str = "carpet"  # carpet | wood | tile | concrete
    wall_color_top: str = "#4B3F33"
    wall_color_mid: str = "#8E7550"
    wall_color_low: str = "#5F4A36"
    door_color: str = "#62432F"
    door_frame_color: str = "#4B3424"
    plaque_color: str = "#C8A65C"
    sconce_glow_color: str = "#D9B45B"
    runner_color: str = "#6B3038"
    runner_trim_color: str = "#C29C54"
    side_doors: List[str] = field(default_factory=lambda: ["6A", "6B"])
    sconce_count_per_side: int = 2
    door_number_end: str = "6B"


def validate_layer_order(layer_names: List[str]) -> List[str]:
    """Return any violations where a later item renders below an earlier layer."""
    violations: List[str] = []
    prev_idx = -1
    for name in layer_names:
        if name not in LAYER_INDEX:
            violations.append(f"Unknown render layer: {name}")
            continue
        cur = LAYER_INDEX[name]
        if cur < prev_idx:
            violations.append(f"Layer order violation: {name} ({cur}) rendered after higher index ({prev_idx})")
        prev_idx = max(prev_idx, cur)
    return violations


def validate_chronology(shots: List[dict], location_unlock_times: Dict[str, float]) -> List[str]:
    """
    Ensure no shot visits a location before its story unlock time unless
    explicitly flagged `flash_forward: true`.
    """
    violations: List[str] = []
    for shot in shots:
        loc = shot.get("scene")
        if not loc or shot.get("flash_forward") is True:
            continue
        unlock_t = location_unlock_times.get(loc)
        if unlock_t is not None and float(shot.get("start", 0.0)) + 1e-3 < unlock_t:
            violations.append(
                f"Chronology violation in {shot.get('id')}: scene '{loc}' appears at "
                f"{shot.get('start')}s before unlock at {unlock_t}s (set flash_forward=true if intentional)."
            )
    return violations
