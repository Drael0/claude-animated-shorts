"""Phase 5 unit and integration tests for engine/lighting/ and engine/atmosphere/."""

from __future__ import annotations

import unittest

from engine.atmosphere import (
    AtmosphereState,
    ColorGrade,
    VisualStyleProfile,
    get_visual_style,
    list_visual_styles,
    register_visual_style,
)
from engine.director import DirectorialEngine, NarrativeBeat
from engine.lighting import (
    ExposureSettings,
    LightingCache,
    LightingRig,
    LightSource,
    ShadowQualityBudget,
    attach_object_light,
    compute_character_lighting,
    kelvin_to_rgb,
    plan_scene_lighting,
)
from engine.schema.types import (
    CharacterOutfit,
    CharacterRuntimeState,
    CharacterSheet,
    CreativeBrief,
    EpisodeBrief,
    LocationSheet,
    ProjectSettings,
    SceneEvent,
    WorldState,
)


def _make_director_plan(beats: list[NarrativeBeat], style_id: str = "dark_mystery") -> tuple[object, EpisodeBrief]:
    vs = get_visual_style(style_id)
    style = vs.to_engine_style_profile()
    project = ProjectSettings(series_id="p5-test", series_name="Phase 5 Test", default_style_profile=style_id)
    chars = {
        "c1": CharacterSheet(
            character_id="c1",
            name="Lead",
            skin_color="#e8c3a0",
            hair_color="#2a1f1b",
            hair_style="short",
            outfits={"default": CharacterOutfit("default", "#3a4a5e")},
        )
    }
    locs = {"corridor": LocationSheet("corridor", "Corridor", door_numbers={"d6": "6B"})}
    init = WorldState("p5-test", 1, characters={"c1": CharacterRuntimeState("c1", "corridor", "default")})
    brief = EpisodeBrief(series_id="p5-test", episode=1, narrator_voice_path="dummy.wav")
    engine = DirectorialEngine(characters=chars, locations=locs, style=style, project=project)
    return engine.plan_episode(brief=brief, beats=beats, initial_state=init), brief


class TestPhase5LightingAndAtmosphere(unittest.TestCase):
    def test_all_light_kinds_and_kelvin_conversion(self) -> None:
        warm = kelvin_to_rgb(2800.0)
        cool = kelvin_to_rgb(8000.0)
        self.assertGreater(warm[0], warm[2])  # warm = more red than blue
        self.assertGreater(cool[2], cool[0])  # cool = more blue than red

        rig = LightingRig(rig_id="all_kinds")
        for kind in ("directional", "ambient", "point", "spot", "rim", "environment"):
            rig.lights.append(LightSource(light_id=f"l_{kind}", kind=kind, intensity=1.0))  # type: ignore[arg-type]
        for kind in ("directional", "ambient", "point", "spot", "rim", "environment"):
            self.assertEqual(len(rig.lights_by_kind(kind)), 1)  # type: ignore[arg-type]

        # Object-attached lights
        attach_object_light(rig, object_id="lamp_1", object_kind="street_lamp", position=(-2.0, 3.8, 0.0))
        attach_object_light(rig, object_id="tv_1", object_kind="tv_screen", position=(1.2, 1.0, -1.0))
        attach_object_light(rig, object_id="elev_1", object_kind="elevator_light", position=(0.0, 2.8, 0.0))
        attach_object_light(rig, object_id="door_1", object_kind="door_crack", position=(0.9, 1.3, -1.5))
        self.assertEqual(len(rig.attached_lights("lamp_1")), 1)
        self.assertEqual(len(rig.attached_lights("tv_1")), 1)
        self.assertEqual(len(rig.attached_lights("elev_1")), 1)
        self.assertEqual(len(rig.attached_lights("door_1")), 1)

        # Round-trip serialization
        restored = LightingRig.from_dict(rig.to_dict())
        self.assertEqual(len(restored.lights), len(rig.lights))

    def test_shadow_quality_budget_clamps_and_estimates_vram(self) -> None:
        rig = LightingRig(
            rig_id="heavy",
            lights=[
                LightSource("s1", "directional", intensity=2.0, cast_shadow=True, shadow_softness=0.8, shadow_map_size=2048),
                LightSource("s2", "spot", intensity=1.5, cast_shadow=True, shadow_softness=0.6, shadow_map_size=2048),
                LightSource("s3", "point", intensity=1.2, cast_shadow=True, shadow_softness=0.5, shadow_map_size=2048),
            ],
        )
        preview = ShadowQualityBudget.for_tier("preview")
        resolved = rig.resolve_for_budget(preview)
        active = sum(1 for l in resolved.lights if l.cast_shadow)
        self.assertLessEqual(active, preview.max_shadow_lights)
        self.assertTrue(all(l.shadow_map_size <= 512 for l in resolved.lights))
        self.assertTrue(all(l.shadow_softness == 0.0 for l in resolved.lights))
        self.assertLessEqual(preview.estimate_shadow_vram_mb(active), 2.0)

    def test_atmosphere_selective_effects_and_preview_clamp(self) -> None:
        clean = AtmosphereState()
        self.assertEqual(clean.active_effects(), [])

        heavy = AtmosphereState(
            fog_density=0.4,
            volumetric_strength=0.6,
            rain_intensity=0.5,
            wet_surface_reflectivity=0.7,
            film_grain_strength=0.2,
            color_grade=ColorGrade(saturation=0.8),
        )
        self.assertIn("rain", heavy.active_effects())
        self.assertIn("wet_surfaces", heavy.active_effects())
        clamped = heavy.resolve_for_preview(allow_volumetrics=False, allow_film_grain=False)
        self.assertEqual(clamped.volumetric_strength, 0.0)
        self.assertEqual(clamped.film_grain_strength, 0.0)
        self.assertEqual(clamped.rain_intensity, 0.5)

    def test_six_visual_styles_are_distinct_and_extensible(self) -> None:
        styles = list_visual_styles()
        self.assertGreaterEqual(len(styles), 6)
        required = {
            "cinematic_realism",
            "stylized_animation",
            "dark_mystery",
            "warm_storybook",
            "noir",
            "dreamlike_surrealism",
        }
        self.assertTrue(required.issubset({s.style_id for s in styles}))

        # Verify distinct across lighting, shadow, exposure, contrast, material & atmosphere
        signatures = set()
        for s in styles:
            sig = (
                s.key_temp_k,
                s.shadow_softness,
                s.exposure.exposure_ev,
                s.exposure.contrast,
                s.material_roughness,
                s.atmosphere.fog_density,
                s.atmosphere.color_grade.saturation,
            )
            signatures.add(sig)
            # Bridges cleanly to Phase 1 StyleProfile
            ep = s.to_engine_style_profile()
            self.assertEqual(ep.style_id, s.style_id)
        self.assertEqual(len(signatures), len(styles))

        # Extensibility check
        custom = VisualStyleProfile(
            style_id="test_custom_cyber",
            name="Test Cyber",
            description="Temporary test preset",
            key_color_hex="#ff55cc",
            key_temp_k=6500.0,
            key_intensity=1.8,
            fill_color_hex="#152240",
            fill_intensity=0.22,
            rim_color_hex="#00f0ff",
            rim_intensity=1.0,
            shadow_softness=0.35,
            exposure=ExposureSettings(exposure_ev=-0.2, contrast=1.35),
            palette={"bg_sky": "#090b1a", "wall": "#1e2240", "floor": "#121526", "accent": "#00f0ff", "shadow": "#04050a"},
            material_roughness=0.3,
            material_specularity=0.85,
            outline_ink_strength=0.9,
            atmosphere=AtmosphereState(rain_intensity=0.6, wet_surface_reflectivity=0.9),
            environmental_detail_density=0.85,
        )
        register_visual_style(custom)
        self.assertEqual(get_visual_style("test_custom_cyber").name, "Test Cyber")

    def test_character_light_interaction_flips_with_light_position(self) -> None:
        rig_left = LightingRig(
            rig_id="left_key",
            lights=[
                LightSource("key_l", "point", color_hex="#ffd090", color_temp_k=3200.0, intensity=2.0, position=(-2.5, 1.8, 1.0), range_m=8.0, cast_shadow=True),
                LightSource("rim_r", "rim", color_hex="#80c8ff", color_temp_k=7500.0, intensity=1.1, position=(2.2, 2.0, -1.0), range_m=8.0),
            ],
            environment_intensity=0.18,
        )
        rig_right = LightingRig(
            rig_id="right_key",
            lights=[
                LightSource("key_r", "point", color_hex="#90c8ff", color_temp_k=7800.0, intensity=2.0, position=(2.5, 1.8, 1.0), range_m=8.0, cast_shadow=True),
            ],
            environment_intensity=0.18,
        )
        resp_l = compute_character_lighting(character_id="c1", world_position=(0.0, 0.0, 0.0), rig=rig_left)
        resp_r = compute_character_lighting(character_id="c1", world_position=(0.0, 0.0, 0.0), rig=rig_right)

        # Light on left -> shadow falls right (+); light on right -> shadow falls left (-)
        self.assertGreater(resp_l.shade_dir_x, 0.0)
        self.assertLess(resp_r.shade_dir_x, 0.0)
        self.assertGreater(resp_l.contact_shadow_offset_x, 0.0)
        self.assertLess(resp_r.contact_shadow_offset_x, 0.0)
        self.assertNotEqual(resp_l.face_tint_hex, resp_r.face_tint_hex)

    def test_creative_brief_directives_and_cache(self) -> None:
        beats = [
            NarrativeBeat("b1", "corridor", 2.0, beat_kind="atmosphere", visible_objects=["elevator_box"]),
            NarrativeBeat("b2", "corridor", 2.2, beat_kind="direct", characters=["c1"]),
            NarrativeBeat(
                "b3",
                "corridor",
                2.0,
                beat_kind="reaction",
                characters=["c1"],
                events=[SceneEvent("door_open", 0.5, target_id="d6")],
            ),
        ]
        plan, brief = _make_director_plan(beats, style_id="dark_mystery")
        brief.creative_brief = CreativeBrief(
            desired_feeling="Koridor giderek daha karanlık ve boğucu hissettirsin",
            lighting_and_audio_notes="Kapı açıldığında içeriden soğuk bir ışık yayılsın, gerilim yükseldikçe kontrast değişsin",
        )
        cache = LightingCache()
        lp1 = plan_scene_lighting(director_plan=plan, brief=brief, style="dark_mystery", cache=cache)
        lp2 = plan_scene_lighting(director_plan=plan, brief=brief, style="dark_mystery", cache=cache)

        ids = [s.shot_id for s in plan.scene_plan.shots]
        s1, s3 = lp1.shots[ids[0]], lp1.shots[ids[-1]]
        # Exposure drops, contrast & fog rise progressively
        self.assertLess(s3.rig.exposure.exposure_ev, s1.rig.exposure.exposure_ev)
        self.assertGreater(s3.rig.exposure.contrast, s1.rig.exposure.contrast)
        self.assertGreater(s3.atmosphere.fog_density, s1.atmosphere.fog_density)
        # Door open shot gets cold light spill attached to door_crack
        self.assertEqual(len(s3.rig.attached_lights("door_crack")), 1)
        # Elevator box visible in shot 1 gets practical light
        self.assertEqual(len(s1.rig.attached_lights("elevator_box")), 1)
        # Cache hits on second pass
        self.assertEqual(lp2.cache_hits, 3)

    def test_phone_only_and_warm_nostalgic_directives(self) -> None:
        beats = [NarrativeBeat("b1", "corridor", 2.0, beat_kind="reaction", characters=["c1"])]
        plan, brief = _make_director_plan(beats, style_id="cinematic_realism")
        sid = plan.scene_plan.shots[0].shot_id
        brief.creative_brief = CreativeBrief(
            lighting_and_audio_notes="Karakterin yüzünde yalnızca telefon ekranının ışığı bulunsun"
        )
        lp_phone = plan_scene_lighting(director_plan=plan, brief=brief, style="cinematic_realism")
        sh = lp_phone.shots[sid]
        self.assertEqual(len(sh.rig.attached_lights("phone_screen")), 1)
        self.assertLess(sh.rig.environment_intensity, 0.15)

        brief.creative_brief = CreativeBrief(desired_feeling="Sahne sıcak ve nostaljik bir atmosfer taşısın")
        lp_warm = plan_scene_lighting(director_plan=plan, brief=brief, style="cinematic_realism")
        sh_w = lp_warm.shots[sid]
        self.assertLess(sh_w.rig.exposure.white_balance_k, 4200.0)
        self.assertGreater(sh_w.atmosphere.dust_density, 0.1)


if __name__ == "__main__":
    unittest.main()
