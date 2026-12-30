"""Scene-based lighting and atmosphere planner integrating Phases 1, 3, and 5.

Translates generic creative instructions (from ``CreativeBrief``) and
``DirectorPlan`` shot/event sequences into time-varying ``LightingRig`` and
``AtmosphereState`` specs — completely independent of any specific story.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, Any

from engine.director.planner import DirectorPlan
from engine.lighting.types import (
    LightingRig,
    LightSource,
    ShadowQualityBudget,
    attach_object_light,
)
from engine.schema.types import EpisodeBrief

if TYPE_CHECKING:
    from engine.atmosphere.styles import VisualStyleProfile
    from engine.atmosphere.types import AtmosphereState


@dataclass
class ShotLightingSpec:
    """Resolved lighting, atmosphere, and budget snapshot for a single shot."""

    shot_id: str
    start_s: float
    end_s: float
    rig: LightingRig
    atmosphere: AtmosphereState
    applied_directives: list[str] = field(default_factory=list)
    estimated_shadow_vram_mb: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "shot_id": self.shot_id,
            "start_s": self.start_s,
            "end_s": self.end_s,
            "rig": self.rig.to_dict(),
            "atmosphere": self.atmosphere.to_dict(),
            "applied_directives": list(self.applied_directives),
            "estimated_shadow_vram_mb": self.estimated_shadow_vram_mb,
        }


@dataclass
class SceneLightingPlan:
    """Full episode lighting & atmosphere plan keyed by ``shot_id``."""

    style_id: str
    budget_tier: str
    shots: dict[str, ShotLightingSpec]
    cache_hits: int = 0
    cache_misses: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "style_id": self.style_id,
            "budget_tier": self.budget_tier,
            "shots": {k: v.to_dict() for k, v in self.shots.items()},
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
        }


class LightingCache:
    """Simple deterministic cache avoiding redundant rig/atmosphere recomputation."""

    def __init__(self) -> None:
        self._store: dict[str, ShotLightingSpec] = {}
        self.hits: int = 0
        self.misses: int = 0

    @staticmethod
    def make_key(payload: dict[str, Any]) -> str:
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:20]

    def get(self, key: str) -> ShotLightingSpec | None:
        val = self._store.get(key)
        if val is not None:
            self.hits += 1
        else:
            self.misses += 1
        return val

    def put(self, key: str, spec: ShotLightingSpec) -> None:
        self._store[key] = spec


def parse_lighting_directives(text: str) -> dict[str, bool]:
    """Extract story-independent visual mood directives from free-form brief text."""
    low = (text or "").lower()
    return {
        "progressive_dark": any(
            k in low for k in ("giderek karan", "daha karanlık", "boğucu", "progressively dark", "darker and darker", "closing in")
        ),
        "phone_only": any(
            k in low for k in ("yalnızca telefon", "sadece telefon", "phone screen only", "only phone", "telefon ekranının ışığı")
        ),
        "warm_nostalgic": any(
            k in low for k in ("sıcak", "nostaljik", "golden", "warm", "nostalgic")
        ),
        "door_cold_spill": any(
            k in low for k in ("soğuk bir ışık", "soğuk ışık", "cold light", "icy light", "kapı açıldığında")
        ),
        "tension_color_shift": any(
            k in low for k in ("gerilim yükseldikçe", "tension rises", "kontrast değişsin", "shift with tension")
        ),
        "rain": any(k in low for k in ("yağmur", "rain", "wet street", "ıslak")),
        "smoke_mist": any(k in low for k in ("sis", "duman", "mist", "smoke", "fog")),
    }


def plan_scene_lighting(
    *,
    director_plan: DirectorPlan,
    brief: EpisodeBrief,
    style: VisualStyleProfile | str,
    budget: ShadowQualityBudget | None = None,
    cache: LightingCache | None = None,
) -> SceneLightingPlan:
    """Generate a budget-aware, directive-driven ``SceneLightingPlan``."""
    from engine.atmosphere.styles import get_visual_style
    from engine.atmosphere.types import AtmosphereState, ColorGrade

    profile = get_visual_style(style) if isinstance(style, str) else style
    q_budget = budget or ShadowQualityBudget.for_tier("balanced")
    l_cache = cache or LightingCache()

    brief_text = ""
    if brief.creative_brief:
        parts = [
            brief.creative_brief.desired_feeling,
            brief.creative_brief.lighting_and_audio_notes,
            brief.creative_brief.ending_direction,
            " ".join(brief.creative_brief.must_show),
        ]
        brief_text = " | ".join(p for p in parts if p)
    directives = parse_lighting_directives(brief_text)

    shots_out: dict[str, ShotLightingSpec] = {}
    all_shots = director_plan.scene_plan.shots
    total = max(1, len(all_shots))

    for idx, shot in enumerate(all_shots):
        progress = 0.0 if total == 1 else idx / (total - 1)
        sig = {
            "style_id": profile.style_id,
            "tier": q_budget.tier,
            "shot_id": shot.shot_id,
            "progress": round(progress, 3),
            "events": [e.event_type for e in shot.events],
            "objects": sorted(shot.visible_objects),
            "directives": directives,
            "beat_kind": shot.beat_kind,
        }
        ckey = l_cache.make_key(sig)
        cached = l_cache.get(ckey)
        if cached is not None:
            shots_out[shot.shot_id] = cached
            continue

        rig = profile.build_base_rig(rig_id=f"{shot.shot_id}_{profile.style_id}")
        atmo = AtmosphereState.from_dict(profile.atmosphere.to_dict())
        applied: list[str] = []

        # Progressive darkening / suffocating corridor ramp
        if directives["progressive_dark"]:
            rig.exposure.exposure_ev = round(rig.exposure.exposure_ev - 0.55 * progress, 3)
            rig.exposure.contrast = round(rig.exposure.contrast + 0.28 * progress, 3)
            rig.environment_intensity = round(max(0.06, rig.environment_intensity * (1.0 - 0.62 * progress)), 3)
            atmo.fog_density = min(0.85, atmo.fog_density + 0.28 * progress)
            atmo.vignette_strength = min(0.85, atmo.vignette_strength + 0.30 * progress)
            applied.append("progressive_dark")

        # Tension-driven color temperature & contrast shift
        if directives["tension_color_shift"]:
            rig.exposure.contrast = round(rig.exposure.contrast + 0.24 * progress, 3)
            rig.exposure.white_balance_k = round(rig.exposure.white_balance_k + 1200.0 * progress, 1)
            atmo.color_grade = ColorGrade(
                shadows_rgb=(
                    max(0.7, atmo.color_grade.shadows_rgb[0] - 0.12 * progress),
                    atmo.color_grade.shadows_rgb[1],
                    min(1.2, atmo.color_grade.shadows_rgb[2] + 0.12 * progress),
                ),
                midtones_rgb=atmo.color_grade.midtones_rgb,
                highlights_rgb=atmo.color_grade.highlights_rgb,
                saturation=max(0.25, atmo.color_grade.saturation - 0.22 * progress),
                temperature_shift=atmo.color_grade.temperature_shift - 0.35 * progress,
            )
            applied.append("tension_color_shift")

        # Warm nostalgic override
        if directives["warm_nostalgic"]:
            for l in rig.lights:
                if l.kind == "directional":
                    l.color_temp_k = 3100.0
                    l.color_hex = "#ffd39c"
                    l.shadow_softness = max(l.shadow_softness, 0.78)
            rig.exposure.white_balance_k = 3900.0
            atmo.dust_density = max(atmo.dust_density, 0.22)
            atmo.depth_haze = max(atmo.depth_haze, 0.28)
            atmo.film_grain_strength = max(atmo.film_grain_strength, 0.06)
            atmo.color_grade.temperature_shift = max(atmo.color_grade.temperature_shift, 0.32)
            applied.append("warm_nostalgic")

        # Phone screen ONLY illumination mode (drops ambient/key, attaches close cool point light)
        if directives["phone_only"]:
            rig.environment_intensity = 0.07
            for l in rig.lights:
                if l.kind in ("directional", "ambient"):
                    l.intensity = round(l.intensity * 0.12, 3)
            attach_object_light(
                rig,
                object_id="phone_screen",
                object_kind="phone_screen",
                position=(0.0, 1.35, 0.55),
                intensity_scale=1.35,
            )
            atmo.vignette_strength = max(atmo.vignette_strength, 0.56)
            applied.append("phone_only")

        # Door opening with cold light spill
        has_door_open = any(e.event_type in ("door_open", "open_door", "door_creak") for e in shot.events)
        if directives["door_cold_spill"] and (has_door_open or idx == total - 1):
            attach_object_light(
                rig,
                object_id="door_crack",
                object_kind="door_crack",
                position=(1.1, 1.35, -1.6),
                target=(0.0, 0.85, 1.2),
                intensity_scale=1.25,
            )
            atmo.volumetric_strength = max(atmo.volumetric_strength, 0.45)
            applied.append("door_cold_spill")

        # Atmospheric weather flags from brief
        if directives["rain"]:
            atmo.rain_intensity = max(atmo.rain_intensity, 0.48)
            atmo.wet_surface_reflectivity = max(atmo.wet_surface_reflectivity, 0.62)
            applied.append("rain_atmosphere")
        if directives["smoke_mist"]:
            atmo.mist_density = max(atmo.mist_density, 0.36)
            atmo.fog_density = max(atmo.fog_density, 0.30)
            applied.append("smoke_mist")

        # Attach practical lights for recognized visible objects
        for obj_id in shot.visible_objects:
            ol = obj_id.lower()
            if any(k in ol for k in ("lamp", "street_lamp")):
                attach_object_light(rig, object_id=obj_id, object_kind="street_lamp", position=(-1.8, 3.8, -0.8))
            elif "tv" in ol or "monitor" in ol:
                attach_object_light(rig, object_id=obj_id, object_kind="tv_screen", position=(1.4, 1.1, -1.2))
            elif "elevator" in ol or "lift" in ol:
                attach_object_light(rig, object_id=obj_id, object_kind="elevator_light", position=(0.0, 2.75, -0.4))

        # Apply hardware quality budget
        rig_b = rig.resolve_for_budget(q_budget)
        atmo_b = atmo.resolve_for_preview(
            allow_volumetrics=q_budget.allow_volumetrics,
            allow_film_grain=q_budget.allow_film_grain,
        )
        active_shadows = sum(1 for l in rig_b.lights if l.cast_shadow)
        spec = ShotLightingSpec(
            shot_id=shot.shot_id,
            start_s=shot.start_s,
            end_s=shot.end_s,
            rig=rig_b,
            atmosphere=atmo_b,
            applied_directives=applied,
            estimated_shadow_vram_mb=q_budget.estimate_shadow_vram_mb(active_shadows),
        )
        l_cache.put(ckey, spec)
        shots_out[shot.shot_id] = spec

    return SceneLightingPlan(
        style_id=profile.style_id,
        budget_tier=q_budget.tier,
        shots=shots_out,
        cache_hits=l_cache.hits,
        cache_misses=l_cache.misses,
    )
