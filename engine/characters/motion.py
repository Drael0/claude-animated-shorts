"""Procedural motion cycles with CoG bob, shoulder roll, head lag, and transitions."""

from __future__ import annotations

import math
from copy import deepcopy

from engine.characters.rig import RigPose, build_base_rig
from engine.schema.types import AngleName, CharacterSheet


def _smoothstep(u: float) -> float:
    c = max(0.0, min(1.0, u))
    return c * c * (3.0 - 2.0 * c)


def _clone_pose(base: RigPose) -> RigPose:
    return deepcopy(base)


def pose_walk(base: RigPose, phase: float) -> RigPose:
    """Natural walk cycle (phase 0..1) with weight shift, arm counter-swing, and head lag."""
    p = _clone_pose(base)
    ang = phase * 2.0 * math.pi
    s = math.sin(ang)
    c = math.cos(ang)
    dim = p.dimensions

    bob = -abs(s) * dim.head_height * 0.05
    p.cog_offset_y = round(bob, 2)
    p.cog_offset_x = round(c * 4.5 if p.angle in ("front", "back") else 0.0, 2)
    p.torso_tilt_rad = round((0.055 if p.angle == "side" else 0.02 * c), 4)
    p.shoulder_roll_rad = round(0.045 * s, 4)
    p.head_lag_x = round(-math.sin(ang - 0.55) * 6.0, 2)
    p.head_tilt_rad = round(0.02 * math.sin(ang - 0.45), 4)

    stride = dim.leg_length * (0.28 if p.angle == "side" else 0.14)
    lift = dim.leg_length * 0.11

    hip_l, hip_r = p.joints["hip_l"], p.joints["hip_r"]
    p.joints["pelvis"] = (p.joints["pelvis"][0] + p.cog_offset_x, p.joints["pelvis"][1] + bob)
    p.joints["torso_top"] = (p.joints["torso_top"][0] + p.cog_offset_x, p.joints["torso_top"][1] + bob)
    p.joints["head_center"] = (p.joints["head_center"][0] + p.cog_offset_x, p.joints["head_center"][1] + bob)
    p.joints["hip_l"] = (hip_l[0] + p.cog_offset_x, hip_l[1] + bob)
    p.joints["hip_r"] = (hip_r[0] + p.cog_offset_x, hip_r[1] + bob)
    hip_l, hip_r = p.joints["hip_l"], p.joints["hip_r"]

    # Planted / lifted alternating feet
    fl_x = hip_l[0] + s * stride
    fr_x = hip_r[0] - s * stride
    fl_y = dim.sole_y - max(0.0, s) * lift
    fr_y = dim.sole_y - max(0.0, -s) * lift
    p.joints["foot_l"] = (round(fl_x, 2), round(fl_y, 2))
    p.joints["foot_r"] = (round(fr_x, 2), round(fr_y, 2))
    p.joints["knee_l"] = (round((hip_l[0] + fl_x) * 0.5 + (14.0 if p.angle == "side" else 0.0), 2), round((hip_l[1] + fl_y) * 0.5, 2))
    p.joints["knee_r"] = (round((hip_r[0] + fr_x) * 0.5 + (14.0 if p.angle == "side" else 0.0), 2), round((hip_r[1] + fr_y) * 0.5, 2))

    # Opposing arm swing
    swing = dim.arm_lower_length * 0.36
    p.joints["hand_l"] = (round(p.joints["hand_l"][0] - s * swing, 2), round(p.joints["hand_l"][1] - abs(s) * 14.0, 2))
    p.joints["hand_r"] = (round(p.joints["hand_r"][0] + s * swing, 2), round(p.joints["hand_r"][1] - abs(s) * 14.0, 2))
    p.joints["elbow_l"] = (round((p.joints["shoulder_l"][0] + p.joints["hand_l"][0]) * 0.5, 2), round((p.joints["shoulder_l"][1] + p.joints["hand_l"][1]) * 0.5, 2))
    p.joints["elbow_r"] = (round((p.joints["shoulder_r"][0] + p.joints["hand_r"][0]) * 0.5, 2), round((p.joints["shoulder_r"][1] + p.joints["hand_r"][1]) * 0.5, 2))
    return p


def pose_run(base: RigPose, phase: float) -> RigPose:
    """Energetic run cycle with forward lean, higher knee lift, and pronounced head lag."""
    p = pose_walk(base, phase)
    ang = phase * 2.0 * math.pi
    s = math.sin(ang)
    dim = p.dimensions
    p.cog_offset_y = round(-abs(s) * dim.head_height * 0.11, 2)
    p.torso_tilt_rad = round(0.16 if p.angle == "side" else 0.04 * s, 4)
    p.head_lag_x = round(-math.sin(ang - 0.7) * 10.0, 2)
    p.joints["foot_l"] = (p.joints["foot_l"][0], round(p.joints["foot_l"][1] - max(0.0, s) * 28.0, 2))
    p.joints["foot_r"] = (p.joints["foot_r"][0], round(p.joints["foot_r"][1] - max(0.0, -s) * 28.0, 2))
    return p


def pose_turn(
    sheet: CharacterSheet,
    u: float,
    outfit_id: str | None = None,
    *,
    expression: str = "neutral",
) -> RigPose:
    """Turn sequence smoothly stepping across front -> three_quarter -> side -> back."""
    order: list[AngleName] = ["front", "three_quarter", "side", "back"]
    su = _smoothstep(u)
    idx = min(len(order) - 1, int(su * len(order)))
    p = build_base_rig(sheet, order[idx], outfit_id, expression=expression)
    p.head_lag_x = round(math.sin(su * math.pi) * -6.0, 2)
    p.shoulder_roll_rad = round(math.sin(su * math.pi) * 0.03, 4)
    return p


def pose_sit(base: RigPose, seat_drop_ratio: float = 0.40) -> RigPose:
    """Seated posture with bent knees and grounded feet."""
    p = _clone_pose(base)
    dim = p.dimensions
    drop = dim.leg_length * seat_drop_ratio
    p.is_sitting = True
    p.cog_offset_y = round(drop * 0.08, 2)

    for k in ("pelvis", "torso_top", "head_center", "shoulder_l", "shoulder_r", "elbow_l", "elbow_r", "hand_l", "hand_r", "hip_l", "hip_r"):
        x, y = p.joints[k]
        p.joints[k] = (x, round(y + drop, 2))

    # Forward/side knee bend while keeping feet planted at sole_y
    knee_shift = 42.0 if p.angle == "side" else 14.0
    p.joints["knee_l"] = (round(p.joints["hip_l"][0] + knee_shift, 2), round(p.joints["hip_l"][1] + dim.leg_length * 0.06, 2))
    p.joints["knee_r"] = (round(p.joints["hip_r"][0] + knee_shift, 2), round(p.joints["hip_r"][1] + dim.leg_length * 0.06, 2))
    p.joints["foot_l"] = (round(p.joints["knee_l"][0] - 4.0, 2), dim.sole_y)
    p.joints["foot_r"] = (round(p.joints["knee_r"][0] - 4.0, 2), dim.sole_y)
    return p


def pose_stand_transition(base: RigPose, u: float) -> RigPose:
    """Smooth sit-to-stand transition (u=0 seated, u=1 standing) with forward weight lean."""
    su = _smoothstep(u)
    seated = pose_sit(base)
    if su <= 0.0:
        return seated
    if su >= 1.0:
        return _clone_pose(base)
    p = _clone_pose(base)
    p.is_sitting = su < 0.5
    p.torso_tilt_rad = round(math.sin(su * math.pi) * (0.14 if p.angle == "side" else 0.03), 4)
    for k in base.joints:
        sx, sy = seated.joints[k]
        bx, by = base.joints[k]
        p.joints[k] = (round(sx + (bx - sx) * su, 2), round(sy + (by - sy) * su, 2))
    return p


def blend_expression(pose: RigPose, expr_from: str, expr_to: str, u: float) -> RigPose:
    """Smoothly transition expression metadata (picked up cleanly by renderers)."""
    su = _smoothstep(u)
    pose.expression = expr_to if su >= 0.5 else expr_from
    pose.expression_secondary = expr_from if su >= 0.5 else expr_to
    pose.expression_blend = round(su, 3)
    return pose


def schedule_blink(t_s: float, *, period_s: float = 2.6, duration_s: float = 0.13, offset_s: float = 0.0) -> float:
    """Deterministic natural blink pulse (0=open, 1=closed)."""
    phase = (t_s + offset_s) % period_s
    return 1.0 if phase < duration_s else 0.0
