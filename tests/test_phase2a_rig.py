"""Sub-stage 2A tests: 4-angle CharacterSheet base rig consistency & visual turntable."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from engine.characters import build_base_rig, validate_rig_consistency
from engine.schema import CharacterOutfit, CharacterSheet

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestPhase2ABaseRig(unittest.TestCase):
    def _make_generic_character(self) -> CharacterSheet:
        return CharacterSheet(
            character_id="generic_explorer",
            name="Generic Explorer",
            skin_color="#eccfb4",
            hair_color="#3b2c20",
            hair_style="swoop",
            face_mode="flat",
            default_outfit_id="field_coat",
            outfits={
                "field_coat": CharacterOutfit(
                    outfit_id="field_coat",
                    primary_color="#3a6b5c",
                    secondary_color="#efe9dd",
                )
            },
        )

    def test_all_four_angles_share_identical_identity(self) -> None:
        sheet = self._make_generic_character()
        poses = [build_base_rig(sheet, angle) for angle in ("front", "three_quarter", "side", "back")]
        issues = validate_rig_consistency(poses)
        self.assertEqual(issues, [], msg=f"Consistency drift: {issues}")
        # Verify vertical heights (crown, hip, sole) stay locked across angles
        ref_pelvis_y = poses[0].joints["pelvis"][1]
        ref_head_y = poses[0].joints["head_center"][1]
        for p in poses[1:]:
            self.assertAlmostEqual(p.joints["pelvis"][1], ref_pelvis_y, places=2)
            self.assertAlmostEqual(p.joints["head_center"][1], ref_head_y, places=2)

    def test_unsupported_angle_and_outfit_rejected(self) -> None:
        sheet = self._make_generic_character()
        sheet.supported_angles = ["front"]
        with self.assertRaises(ValueError):
            build_base_rig(sheet, "back")
        with self.assertRaises(ValueError):
            build_base_rig(sheet, "front", outfit_id="nonexistent")

    def test_consistency_validator_catches_injected_drift(self) -> None:
        sheet = self._make_generic_character()
        front = build_base_rig(sheet, "front")
        side = build_base_rig(sheet, "side")
        side.style_tokens["skin_color"] = "#ff0000"
        side.dimensions.head_height += 12.0
        issues = validate_rig_consistency([front, side])
        self.assertGreaterEqual(len(issues), 2)

    def test_fixture_characters_build_all_angles(self) -> None:
        raw = json.loads((REPO_ROOT / "projects" / "bir-kat-yukari" / "series_fixture.json").read_text(encoding="utf-8"))
        for cid, cdata in raw["characters"].items():
            sheet = CharacterSheet.from_dict(cdata)
            poses = [build_base_rig(sheet, a) for a in ("front", "three_quarter", "side", "back")]
            self.assertEqual(validate_rig_consistency(poses), [], msg=f"Drift for {cid}")


if __name__ == "__main__":
    unittest.main()
