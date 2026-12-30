"""Extensible visual style profiles (6 distinct built-in genres).

Each profile defines lighting behavior, shadow softness, color palette, contrast,
exposure, atmosphere density, material appearance, post-processing, environmental
detail density, and camera mood recommendations — NOT just a color filter.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from engine.atmosphere.types import AtmosphereState, ColorGrade
from engine.lighting.types import ExposureSettings, LightingRig, LightSource
from engine.schema.types import StyleProfile


@dataclass
class VisualStyleProfile:
    """Rich, extensible visual direction preset."""

    style_id: str
    name: str
    description: str
    # Lighting behavior
    key_color_hex: str
    key_temp_k: float
    key_intensity: float
    fill_color_hex: str
    fill_intensity: float
    rim_color_hex: str
    rim_intensity: float
    shadow_softness: float
    # Camera tonal defaults
    exposure: ExposureSettings
    # Palette & materials
    palette: dict[str, str]
    material_roughness: float  # 0 (glossy) .. 1 (matte)
    material_specularity: float  # 0 .. 1
    outline_ink_strength: float  # 0 .. 1
    # Atmosphere & post-processing
    atmosphere: AtmosphereState
    # Scene density & cinematography guidance
    environmental_detail_density: float  # 0.2 .. 1.0
    camera_mood_recommendations: list[str] = field(default_factory=list)
    pacing: str = "measured"
    audio_mood: str = "neutral"
    captions_enabled_default: bool = False

    def build_base_rig(self, rig_id: str | None = None) -> LightingRig:
        """Instantiate a starter ``LightingRig`` embodying this style profile."""
        return LightingRig(
            rig_id=rig_id or f"rig_{self.style_id}",
            lights=[
                LightSource(
                    light_id="key",
                    kind="directional",
                    color_hex=self.key_color_hex,
                    color_temp_k=self.key_temp_k,
                    intensity=self.key_intensity,
                    position=(3.2, 4.8, 3.0),
                    target=(0.0, 1.0, 0.0),
                    cast_shadow=True,
                    shadow_softness=self.shadow_softness,
                    shadow_map_size=1024,
                ),
                LightSource(
                    light_id="ambient_fill",
                    kind="ambient",
                    color_hex=self.fill_color_hex,
                    color_temp_k=5500.0,
                    intensity=self.fill_intensity,
                ),
                LightSource(
                    light_id="rim_back",
                    kind="rim",
                    color_hex=self.rim_color_hex,
                    color_temp_k=6200.0,
                    intensity=self.rim_intensity,
                    position=(-2.8, 2.6, -2.5),
                    target=(0.0, 1.2, 0.0),
                    range_m=9.0,
                ),
            ],
            exposure=ExposureSettings(**self.exposure.to_dict()),
            environment_intensity=max(0.08, min(0.85, self.fill_intensity + 0.12)),
            environment_color_hex=self.fill_color_hex,
            notes=f"Generated from style profile '{self.style_id}'",
        )

    def to_engine_style_profile(self) -> StyleProfile:
        """Bridge cleanly to Phase 1 ``engine.schema.types.StyleProfile``."""
        return StyleProfile(
            style_id=self.style_id,
            name=self.name,
            captions_enabled_default=self.captions_enabled_default,
            palette=dict(self.palette),
            lighting_preset=self.style_id,
            pacing=self.pacing if self.pacing in ("slow", "measured", "energetic") else "measured",  # type: ignore[arg-type]
            camera_language=list(self.camera_mood_recommendations),
            allow_film_grain=self.atmosphere.film_grain_strength > 0.01,
            audio_mood=self.audio_mood,
        )

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["exposure"] = self.exposure.to_dict()
        d["atmosphere"] = self.atmosphere.to_dict()
        return d


_STYLE_REGISTRY: dict[str, VisualStyleProfile] = {}


def register_visual_style(profile: VisualStyleProfile) -> None:
    """Register or override a ``VisualStyleProfile`` without modifying engine core."""
    _STYLE_REGISTRY[profile.style_id] = profile


def get_visual_style(style_id: str) -> VisualStyleProfile:
    if style_id not in _STYLE_REGISTRY:
        raise KeyError(f"Unknown visual style profile: {style_id!r}. Available: {sorted(_STYLE_REGISTRY)}")
    return _STYLE_REGISTRY[style_id]


def list_visual_styles() -> list[VisualStyleProfile]:
    return [_STYLE_REGISTRY[k] for k in sorted(_STYLE_REGISTRY)]


# ---------------------------------------------------------------- 6 Built-in Visual Style Profiles
register_visual_style(
    VisualStyleProfile(
        style_id="cinematic_realism",
        name="Cinematic Realism",
        description="Balanced naturalistic lighting, soft depth haze, controlled contrast, restrained grain.",
        key_color_hex="#fff2dc",
        key_temp_k=4800.0,
        key_intensity=1.65,
        fill_color_hex="#8da5c4",
        fill_intensity=0.34,
        rim_color_hex="#bcd6f7",
        rim_intensity=0.72,
        shadow_softness=0.58,
        exposure=ExposureSettings(exposure_ev=0.0, contrast=1.12, highlights=-0.12, shadows=0.05, white_balance_k=5200.0),
        palette={"bg_sky": "#2f3d4f", "wall": "#66707d", "floor": "#3b4048", "accent": "#d9a066", "shadow": "#18202c"},
        material_roughness=0.55,
        material_specularity=0.45,
        outline_ink_strength=0.68,
        atmosphere=AtmosphereState(
            fog_density=0.14,
            fog_color_hex="#6f8299",
            volumetric_strength=0.22,
            depth_haze=0.28,
            dust_density=0.12,
            vignette_strength=0.22,
            film_grain_strength=0.08,
            color_grade=ColorGrade((0.94, 0.97, 1.04), (1.0, 1.0, 1.0), (1.05, 1.02, 0.97), saturation=0.96, temperature_shift=0.05),
        ),
        environmental_detail_density=0.80,
        camera_mood_recommendations=["establishing", "medium", "ots", "tracking", "closeup"],
        pacing="measured",
        audio_mood="dramatic natural",
    )
)

register_visual_style(
    VisualStyleProfile(
        style_id="stylized_animation",
        name="Stylized Animation",
        description="Clean vibrant 2D-meets-3D colors, crisp readable silhouettes, bright key and gentle haze.",
        key_color_hex="#fff9e8",
        key_temp_k=5600.0,
        key_intensity=1.95,
        fill_color_hex="#9cc8f5",
        fill_intensity=0.58,
        rim_color_hex="#ffe89e",
        rim_intensity=0.85,
        shadow_softness=0.72,
        exposure=ExposureSettings(exposure_ev=0.22, contrast=1.04, highlights=0.08, shadows=0.18, white_balance_k=5600.0),
        palette={"bg_sky": "#66a9e8", "wall": "#e8d6bd", "floor": "#7d8ea6", "accent": "#f07c4f", "shadow": "#3c4b6e"},
        material_roughness=0.78,
        material_specularity=0.22,
        outline_ink_strength=0.95,
        atmosphere=AtmosphereState(
            depth_haze=0.16,
            ambient_particles=0.18,
            vignette_strength=0.08,
            film_grain_strength=0.0,
            color_grade=ColorGrade((0.96, 0.98, 1.05), (1.02, 1.01, 1.0), (1.05, 1.04, 1.0), saturation=1.22, temperature_shift=0.08),
        ),
        environmental_detail_density=0.62,
        camera_mood_recommendations=["wide", "medium", "tracking", "low_angle"],
        pacing="energetic",
        audio_mood="bright playful",
    )
)

register_visual_style(
    VisualStyleProfile(
        style_id="dark_mystery",
        name="Dark Mystery",
        description="Low-key cool shadows, tight practical lights, visible dust/mist, brooding depth.",
        key_color_hex="#c6ddff",
        key_temp_k=6800.0,
        key_intensity=1.18,
        fill_color_hex="#405675",
        fill_intensity=0.30,
        rim_color_hex="#8bcbe8",
        rim_intensity=0.95,
        shadow_softness=0.46,
        exposure=ExposureSettings(exposure_ev=-0.16, contrast=1.16, highlights=-0.04, shadows=-0.04, white_balance_k=6600.0),
        palette={"bg_sky": "#182336", "wall": "#3c4b61", "floor": "#252f3f", "accent": "#66baba", "shadow": "#0d131f"},
        material_roughness=0.48,
        material_specularity=0.58,
        outline_ink_strength=0.82,
        atmosphere=AtmosphereState(
            fog_density=0.38,
            fog_color_hex="#243347",
            volumetric_strength=0.46,
            depth_haze=0.44,
            dust_density=0.30,
            mist_density=0.28,
            vignette_strength=0.48,
            film_grain_strength=0.14,
            color_grade=ColorGrade((0.86, 0.94, 1.08), (0.94, 0.98, 1.04), (0.98, 1.02, 1.08), saturation=0.76, temperature_shift=-0.24),
        ),
        environmental_detail_density=0.75,
        camera_mood_recommendations=["establishing", "closeup", "extreme_closeup", "ots", "low_angle"],
        pacing="slow",
        audio_mood="dark suspense thriller",
    )
)

register_visual_style(
    VisualStyleProfile(
        style_id="warm_storybook",
        name="Warm Storybook",
        description="Golden-hour warmth, soft painterly shadows, cozy dust motes, gentle vignette.",
        key_color_hex="#ffd294",
        key_temp_k=3200.0,
        key_intensity=1.78,
        fill_color_hex="#b89878",
        fill_intensity=0.46,
        rim_color_hex="#ffe2ad",
        rim_intensity=0.88,
        shadow_softness=0.82,
        exposure=ExposureSettings(exposure_ev=0.14, contrast=0.96, highlights=0.06, shadows=0.16, white_balance_k=3800.0),
        palette={"bg_sky": "#d99d6a", "wall": "#d9c2a3", "floor": "#7a5b44", "accent": "#cf6b42", "shadow": "#4a3228"},
        material_roughness=0.84,
        material_specularity=0.18,
        outline_ink_strength=0.76,
        atmosphere=AtmosphereState(
            fog_density=0.12,
            fog_color_hex="#e6be91",
            volumetric_strength=0.28,
            depth_haze=0.32,
            ambient_particles=0.32,
            dust_density=0.24,
            vignette_strength=0.28,
            film_grain_strength=0.06,
            color_grade=ColorGrade((1.06, 0.96, 0.88), (1.06, 1.0, 0.90), (1.10, 1.02, 0.88), saturation=1.08, temperature_shift=0.36),
        ),
        environmental_detail_density=0.72,
        camera_mood_recommendations=["establishing", "wide", "medium", "closeup"],
        pacing="slow",
        audio_mood="warm nostalgic relief",
    )
)

register_visual_style(
    VisualStyleProfile(
        style_id="noir",
        name="Noir",
        description="High-contrast monochrome ink aesthetic, hard angular shadows, wet streets, heavy grain.",
        key_color_hex="#f2f2f2",
        key_temp_k=5400.0,
        key_intensity=2.15,
        fill_color_hex="#4a4a52",
        fill_intensity=0.26,
        rim_color_hex="#ffffff",
        rim_intensity=1.0,
        shadow_softness=0.22,
        exposure=ExposureSettings(exposure_ev=-0.08, contrast=1.28, highlights=0.14, shadows=-0.06, white_balance_k=5500.0),
        palette={"bg_sky": "#1f1f24", "wall": "#525259", "floor": "#2c2c32", "accent": "#e8e8e8", "shadow": "#101014"},
        material_roughness=0.34,
        material_specularity=0.76,
        outline_ink_strength=1.0,
        atmosphere=AtmosphereState(
            fog_density=0.28,
            fog_color_hex="#55555a",
            volumetric_strength=0.52,
            depth_haze=0.36,
            rain_intensity=0.38,
            wet_surface_reflectivity=0.68,
            smoke_density=0.32,
            vignette_strength=0.62,
            film_grain_strength=0.24,
            color_grade=ColorGrade((0.95, 0.95, 0.95), (1.0, 1.0, 1.0), (1.05, 1.05, 1.05), saturation=0.04, temperature_shift=0.0),
        ),
        environmental_detail_density=0.68,
        camera_mood_recommendations=["low_angle", "high_angle", "closeup", "ots", "insert"],
        pacing="slow",
        audio_mood="noir mystery rain",
    )
)

register_visual_style(
    VisualStyleProfile(
        style_id="dreamlike_surrealism",
        name="Dreamlike Surrealism",
        description="Ethereal pastel lavender/teal lighting, luminous mist, floating particles, ultra-soft shadows.",
        key_color_hex="#f2ccff",
        key_temp_k=6200.0,
        key_intensity=1.55,
        fill_color_hex="#5d5c9e",
        fill_intensity=0.50,
        rim_color_hex="#8ff0e5",
        rim_intensity=0.98,
        shadow_softness=0.94,
        exposure=ExposureSettings(exposure_ev=0.16, contrast=0.88, highlights=0.16, shadows=0.24, white_balance_k=6000.0),
        palette={"bg_sky": "#433475", "wall": "#7f6ea8", "floor": "#3b476e", "accent": "#7cf2dc", "shadow": "#241d45"},
        material_roughness=0.62,
        material_specularity=0.40,
        outline_ink_strength=0.52,
        atmosphere=AtmosphereState(
            fog_density=0.42,
            fog_color_hex="#8c78bf",
            volumetric_strength=0.48,
            depth_haze=0.58,
            ambient_particles=0.62,
            mist_density=0.52,
            vignette_strength=0.34,
            film_grain_strength=0.05,
            color_grade=ColorGrade((0.92, 0.88, 1.12), (1.02, 0.96, 1.08), (1.08, 1.04, 1.12), saturation=1.18, temperature_shift=-0.10),
        ),
        environmental_detail_density=0.55,
        camera_mood_recommendations=["wide", "pov", "high_angle", "tracking", "insert"],
        pacing="slow",
        audio_mood="mystery ethereal",
    )
)
