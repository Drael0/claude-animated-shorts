"""Versioned JSON render bridge connecting Phases 3, 5, and 6 to Remotion/Three.js.

Produces a single self-contained ``render_manifest.json`` without modifying
legacy ``templates/bridge/`` files. Consumed by external/future Remotion
compositions for LightingRig, AtmosphereState, CharacterLightResponse,
EditTimeline, CaptionTrack, and ExportProfile.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from engine.captions.core import CaptionTrack
from engine.director.planner import DirectorPlan
from engine.editing.timeline import EditTimeline
from engine.export.profiles import ExportProfile
from engine.lighting.character_light import compute_character_lighting
from engine.lighting.planner import SceneLightingPlan

MANIFEST_SCHEMA_VERSION = "1.0.0"


def build_render_manifest(
    *,
    director_plan: DirectorPlan,
    lighting_plan: SceneLightingPlan,
    edit_timeline: EditTimeline,
    caption_track: CaptionTrack,
    export_profile: ExportProfile,
    character_positions: dict[str, tuple[float, float, float]] | None = None,
) -> dict[str, Any]:
    """Assemble a Remotion/Three.js-ready render manifest linking Phases 3, 5, and 6."""
    char_pos = character_positions or {"lead": (0.0, 0.0, 0.0)}
    char_lights: dict[str, dict[str, Any]] = {}
    for shot_id, spec in lighting_plan.shots.items():
        char_lights[shot_id] = {
            cid: compute_character_lighting(character_id=cid, world_position=pos, rig=spec.rig).to_dict()
            for cid, pos in char_pos.items()
        }

    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "export_profile": export_profile.to_dict(),
        "edit_timeline": edit_timeline.to_dict(),
        "captions": caption_track.to_dict(),
        "lighting_plan": lighting_plan.to_dict(),
        "character_lighting": char_lights,
        "camera_specs": {k: v.to_dict() for k, v in director_plan.camera_specs.items()},
        "transitions": {k: v.to_dict() for k, v in director_plan.transitions.items()},
    }


def write_render_manifest(manifest: dict[str, Any], output_path: str | Path) -> Path:
    """Write ``render_manifest.json`` safely in UTF-8."""
    p = Path(output_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return p
