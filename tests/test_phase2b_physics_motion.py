"""Sub-stage 2B tests: 2-bone IK clamping, motion cycles, sockets, door hinge, sitting order, and optional viseme."""

from __future__ import annotations

import math
import unittest

from engine.characters import build_base_rig
from engine.characters.motion import (
    blend_expression,
    pose_run,
    pose_sit,
    pose_stand_transition,
    pose_turn,
    pose_walk,
    schedule_blink,
)
from engine.characters.viseme import VisemeConfig, apply_viseme, viseme_from_energy
from engine.physics import (
    DoorHinge,
    SocketBinding,
    apply_arm_ik,
    chair_layer_order,
    check_limb_lengths,
    solve_two_bone_ik,
    validate_pose_interactions,
)
from engine.schema import CharacterOutfit, CharacterSheet


def _make_sheet() -> CharacterSheet:
    return CharacterSheet(
        character_id="test_actor",
        name="Test Actor",
        skin_color="#f0dac0",
        hair_color="#403025",
        hair_style="swoop",
        face_mode="flat",
        default_outfit_id="default",
        outfits={
            "default": CharacterOutfit("default", "#2f5f6d", "#ece9e1", accessories=["phone"])
        },
    )


class TestPhase2BPhysicsAndMotion(unittest.TestCase):
    def test_ik_never_stretches_beyond_max_length(self) -> None:
        res = solve_two_bone_ik((0.0, 0.0), (500.0, 500.0), 100.0, 90.0)
        self.assertTrue(res.clamped)
        self.assertEqual(check_limb_lengths(res.root, res.mid, res.end, 190.0), [])
        self.assertAlmostEqual(res.segment_1_len, 100.0, places=2)
        self.assertAlmostEqual(res.segment_2_len, 90.0, places=2)

    def test_apply_arm_ik_clamps_on_far_target(self) -> None:
        pose = build_base_rig(_make_sheet(), "front")
        res = apply_arm_ik(pose, "r", (900.0, 100.0))
        self.assertTrue(res.clamped)
        self.assertEqual(validate_pose_interactions(pose), [])

    def test_socket_binding_and_invalid_socket_caught(self) -> None:
        pose = build_base_rig(_make_sheet(), "three_quarter")
        SocketBinding("handR", "phone_01", "phone", label="02:13").attach(pose)
        self.assertEqual(validate_pose_interactions(pose), [])
        self.assertIn("handR", pose.held_sockets)

        # Deliberate fault: missing object_id
        pose.held_sockets["handR"]["object_id"] = ""
        issues = validate_pose_interactions(pose)
        self.assertTrue(any("missing object_id" in i for i in issues))

    def test_no_duplicate_arm_layers(self) -> None:
        for angle in ("front", "three_quarter", "side", "back"):
            pose = build_base_rig(_make_sheet(), angle)
            self.assertEqual(validate_pose_interactions(pose), [])
        bad = build_base_rig(_make_sheet(), "front")
        bad.layer_order.append("arms_front")
        self.assertTrue(any("Duplicate arm layers" in i for i in validate_pose_interactions(bad)))

    def test_door_hinge_clamps_angle(self) -> None:
        hinge = DoorHinge(0.0, 0.0, width=100.0, max_open_deg=90.0, open_ratio=1.5)
        self.assertAlmostEqual(hinge.clamped_angle_deg(), 90.0)
        tip = hinge.tip_position()
        self.assertAlmostEqual(math.hypot(tip[0], tip[1]), 100.0, places=3)

        hinge.open_ratio = -0.3
        self.assertAlmostEqual(hinge.clamped_angle_deg(), 0.0)

    def test_chair_layer_order_puts_armrests_above_character(self) -> None:
        order = chair_layer_order()
        self.assertLess(order.index("backrest"), order.index("character"))
        self.assertLess(order.index("character"), order.index("armrests_and_front"))

    def test_motion_cycles_produce_cog_head_lag_and_valid_poses(self) -> None:
        base = build_base_rig(_make_sheet(), "side")
        w0 = pose_walk(base, 0.0)
        w25 = pose_walk(base, 0.25)
        self.assertNotEqual(w25.cog_offset_y, w0.cog_offset_y)
        self.assertNotEqual(w25.shoulder_roll_rad, w0.shoulder_roll_rad)
        self.assertNotEqual(w25.joints["foot_l"], w0.joints["foot_l"])

        r25 = pose_run(base, 0.25)
        self.assertGreater(abs(r25.torso_tilt_rad), abs(w25.torso_tilt_rad))

        t0 = pose_turn(_make_sheet(), 0.0)
        t1 = pose_turn(_make_sheet(), 1.0)
        self.assertEqual(t0.angle, "front")
        self.assertEqual(t1.angle, "back")

        sit = pose_sit(base)
        self.assertTrue(sit.is_sitting)
        mid = pose_stand_transition(base, 0.5)
        self.assertGreater(mid.joints["pelvis"][1], base.joints["pelvis"][1])
        self.assertLess(mid.joints["pelvis"][1], sit.joints["pelvis"][1])

        blend_expression(w0, "neutral", "shocked", 0.8)
        self.assertEqual(w0.expression, "shocked")
        self.assertEqual(schedule_blink(0.05), 1.0)
        self.assertEqual(schedule_blink(1.0), 0.0)

    def test_viseme_off_by_default_and_gated_by_is_speaking(self) -> None:
        # Default config is OFF
        self.assertFalse(VisemeConfig().enabled)
        self.assertEqual(viseme_from_energy(0.95, is_speaking=True), "closed")

        # Even when enabled, non-speaking characters stay closed
        on_cfg = VisemeConfig(enabled=True)
        self.assertEqual(viseme_from_energy(0.95, is_speaking=False, config=on_cfg), "closed")
        self.assertEqual(viseme_from_energy(0.80, is_speaking=True, config=on_cfg), "open_wide")
        self.assertEqual(viseme_from_energy(0.30, is_speaking=True, config=on_cfg), "open_round")

        pose = build_base_rig(_make_sheet(), "front")
        apply_viseme(pose, 0.85, is_speaking=False, config=on_cfg)
        self.assertFalse(pose.is_speaking)
        self.assertEqual(pose.mouth_viseme, "closed")


if __name__ == "__main__":
    unittest.main()
