"""Story-independent lighting engine (Phase 5)."""

from engine.lighting.character_light import CharacterLightResponse, compute_character_lighting
from engine.lighting.planner import (
    LightingCache,
    SceneLightingPlan,
    ShotLightingSpec,
    parse_lighting_directives,
    plan_scene_lighting,
)
from engine.lighting.types import (
    ExposureSettings,
    LightKind,
    LightingRig,
    LightSource,
    QualityTier,
    ShadowQualityBudget,
    attach_object_light,
    hex_to_rgb,
    kelvin_to_rgb,
    rgb_to_hex,
)

__all__ = [
    "CharacterLightResponse",
    "ExposureSettings",
    "LightKind",
    "LightSource",
    "LightingCache",
    "LightingRig",
    "QualityTier",
    "SceneLightingPlan",
    "ShadowQualityBudget",
    "ShotLightingSpec",
    "attach_object_light",
    "compute_character_lighting",
    "hex_to_rgb",
    "kelvin_to_rgb",
    "parse_lighting_directives",
    "plan_scene_lighting",
    "rgb_to_hex",
]
