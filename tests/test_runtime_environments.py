"""Runtime integration & reusable environment catalog tests."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from engine.atmosphere import get_visual_style
from engine.environments import (
    EnvironmentSpec,
    InteractionPoint,
    PracticalAnchor,
    get_environment,
    list_environments,
    register_environment,
)


class TestRuntimeAndEnvironments(unittest.TestCase):
    def test_eight_builtin_environments_and_extensibility(self) -> None:
        envs = list_environments()
        ids = {e.env_id for e in envs}
        required = {
            "apartment_corridor",
            "elevator_interior",
            "apartment_room",
            "street",
            "basement",
            "office",
            "forest",
            "generic_interior",
        }
        self.assertTrue(required.issubset(ids))
        for eid in required:
            spec = get_environment(eid)
            self.assertEqual(len(spec.dimensions_m), 3)
            self.assertGreaterEqual(len(spec.practical_anchors), 1)
            self.assertGreaterEqual(len(spec.interaction_points), 1)
            self.assertTrue(spec.to_dict()["env_id"] == eid)

        # Custom environment registration without touching engine core
        register_environment(
            EnvironmentSpec(
                env_id="custom_rooftop",
                name="Rooftop",
                category="exterior",
                dimensions_m=(12.0, 10.0, 12.0),
                is_enclosed=False,
                practical_anchors=[PracticalAnchor("neon", "street_lamp", (0.0, 2.5, -4.0))],
                interaction_points=[InteractionPoint("ledge", "door", (0.0, 0.0, -5.0))],
            )
        )
        self.assertEqual(get_environment("custom_rooftop").name, "Rooftop")

    def test_dark_mystery_and_noir_shadow_crush_fixed(self) -> None:
        dm = get_visual_style("dark_mystery")
        noir = get_visual_style("noir")
        # Fill & shadows lifted from old crushed values (0.16 / -0.42 and 0.12 / -0.28)
        self.assertGreaterEqual(dm.fill_intensity, 0.25)
        self.assertGreater(dm.exposure.exposure_ev, -0.30)
        self.assertLessEqual(dm.exposure.contrast, 1.25)
        self.assertGreaterEqual(noir.fill_intensity, 0.22)
        self.assertGreater(noir.exposure.exposure_ev, -0.20)
        self.assertLessEqual(noir.exposure.contrast, 1.35)

    def test_remotion_runtime_manifest_exists_and_valid(self) -> None:
        m_path = Path("/home/antigravity/bridge-test/src/videos/engine/manifest.json")
        self.assertTrue(m_path.exists(), "EngineRuntime manifest.json missing")
        data = json.loads(m_path.read_text(encoding="utf-8"))
        for key in ("export_profile", "edit_timeline", "captions", "lighting_plan", "character_lighting", "camera_specs", "environments"):
            self.assertIn(key, data)
        self.assertGreaterEqual(len(data["environments"]), 8)


if __name__ == "__main__":
    unittest.main()
