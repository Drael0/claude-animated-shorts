"""Canonical story-independent character rig driven directly by CharacterSheet.

Design space matches the repository's 600x1000 Pen canvas (soles at y=975) so
new rig outputs can be bridged to Remotion/Three.js billboards via an adapter
without modifying legacy ``templates/bridge/toon.ts``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from engine.schema.types import AngleName, CharacterSheet

CANONICAL_CANVAS_W = 600.0
CANONICAL_CANVAS_H = 1000.0
CANONICAL_SOLE_Y = 975.0
CANONICAL_BODY_HEIGHT = 820.0  # crown-to-sole target in design units


@dataclass
class RigDimensions:
    """Immutable anatomical measurements derived from CharacterSheet."""

    head_height: float
    head_width: float
    torso_height: float
    torso_width: float
    leg_length: float
    arm_upper_length: float
    arm_lower_length: float
    limb_thickness: float
    shoulder_half_width: float
    hip_half_width: float
    sole_y: float = CANONICAL_SOLE_Y

    @property
    def max_arm_length(self) -> float:
        return self.arm_upper_length + self.arm_lower_length

    @property
    def max_leg_length(self) -> float:
        return self.leg_length

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["max_arm_length"] = self.max_arm_length
        d["max_leg_length"] = self.max_leg_length
        return d


@dataclass
class RigPose:
    """Resolved pose + identity payload passed to the renderer or adapter."""

    character_id: str
    outfit_id: str
    angle: AngleName
    dimensions: RigDimensions
    style_tokens: dict[str, Any]
    joints: dict[str, tuple[float, float]]
    expression: str = "neutral"
    expression_secondary: str | None = None
    expression_blend: float = 0.0
    blink: float = 0.0
    gaze_x: float = 0.0
    gaze_y: float = 0.0
    head_tilt_rad: float = 0.0
    head_lag_x: float = 0.0
    torso_tilt_rad: float = 0.0
    shoulder_roll_rad: float = 0.0
    cog_offset_x: float = 0.0
    cog_offset_y: float = 0.0
    mouth_viseme: str = "closed"
    is_sitting: bool = False
    is_speaking: bool = False
    layer_order: list[str] = field(default_factory=list)
    held_sockets: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["joints"] = {k: [v[0], v[1]] for k, v in self.joints.items()}
        d["dimensions"] = self.dimensions.to_dict()
        return d


def compute_dimensions(sheet: CharacterSheet) -> RigDimensions:
    """Compute canonical anatomical proportions from a CharacterSheet."""
    head_h = CANONICAL_BODY_HEIGHT * sheet.head_height_ratio
    head_w = head_h / max(0.5, sheet.head_hw_ratio)
    torso_h = head_h * 1.18
    torso_w = head_w * 0.72
    leg_len = head_h * 1.38
    arm_upper = head_h * 0.56
    arm_lower = head_h * 0.54
    limb_t = max(6.0, head_w * sheet.limb_thickness_ratio)
    return RigDimensions(
        head_height=round(head_h, 2),
        head_width=round(head_w, 2),
        torso_height=round(torso_h, 2),
        torso_width=round(torso_w, 2),
        leg_length=round(leg_len, 2),
        arm_upper_length=round(arm_upper, 2),
        arm_lower_length=round(arm_lower, 2),
        limb_thickness=round(limb_t, 2),
        shoulder_half_width=round(torso_w * 0.44, 2),
        hip_half_width=round(torso_w * 0.24, 2),
        sole_y=CANONICAL_SOLE_Y,
    )


def _angle_layer_order(angle: AngleName) -> list[str]:
    if angle == "back":
        return ["legs", "arms_front", "torso", "head_back"]
    if angle == "side":
        return ["leg_back", "arm_back", "torso", "leg_front", "head", "arm_front"]
    if angle == "three_quarter":
        return ["arm_back", "legs", "torso", "head", "arm_front"]
    return ["legs", "torso", "arms", "head"]


def build_base_rig(
    sheet: CharacterSheet,
    angle: AngleName = "front",
    outfit_id: str | None = None,
    *,
    expression: str = "neutral",
    gaze_x: float = 0.0,
    gaze_y: float = 0.0,
    blink: float = 0.0,
) -> RigPose:
    """Build a canonical standing RigPose for any supported angle from one CharacterSheet."""
    if angle not in sheet.supported_angles:
        raise ValueError(
            f"Angle {angle!r} not in supported_angles for character '{sheet.character_id}': "
            f"{sheet.supported_angles}"
        )
    resolved_outfit = outfit_id or sheet.default_outfit_id
    if resolved_outfit not in sheet.outfits:
        raise ValueError(
            f"Outfit {resolved_outfit!r} not found in CharacterSheet '{sheet.character_id}'"
        )
    outfit = sheet.outfits[resolved_outfit]
    dim = compute_dimensions(sheet)

    cx = CANONICAL_CANVAS_W * 0.5
    sole_y = dim.sole_y
    hip_y = sole_y - dim.leg_length
    torso_top_y = hip_y - dim.torso_height
    head_cy = torso_top_y - dim.head_height * 0.48

    # Angle foreshortening for shoulders/hips while preserving vertical heights
    width_factor = {
        "front": 1.0,
        "back": 1.0,
        "three_quarter": 0.78,
        "side": 0.16,
    }[angle]

    sh_hw = dim.shoulder_half_width * width_factor
    hip_hw = dim.hip_half_width * width_factor
    sh_y = torso_top_y + dim.torso_height * 0.18

    arm_l_x = cx - sh_hw - (12.0 if angle in ("front", "back", "three_quarter") else 6.0)
    arm_r_x = cx + sh_hw + (12.0 if angle in ("front", "back", "three_quarter") else 6.0)
    arm_hang_y = sh_y + dim.arm_upper_length + dim.arm_lower_length * 0.90

    joints: dict[str, tuple[float, float]] = {
        "pelvis": (cx, hip_y),
        "torso_top": (cx, torso_top_y),
        "head_center": (cx, head_cy),
        "shoulder_l": (cx - sh_hw, sh_y),
        "shoulder_r": (cx + sh_hw, sh_y),
        "elbow_l": (arm_l_x, sh_y + dim.arm_upper_length * 0.92),
        "elbow_r": (arm_r_x, sh_y + dim.arm_upper_length * 0.92),
        "hand_l": (arm_l_x + (4.0 if angle != "side" else 14.0), arm_hang_y),
        "hand_r": (arm_r_x - (4.0 if angle != "side" else -10.0), arm_hang_y),
        "hip_l": (cx - hip_hw, hip_y),
        "hip_r": (cx + hip_hw, hip_y),
        "knee_l": (cx - hip_hw * 1.05, hip_y + dim.leg_length * 0.50),
        "knee_r": (cx + hip_hw * 1.05, hip_y + dim.leg_length * 0.50),
        "foot_l": (cx - hip_hw * 1.08, sole_y),
        "foot_r": (cx + hip_hw * 1.08, sole_y),
    }

    style_tokens = {
        "name": sheet.name,
        "skin_color": sheet.skin_color,
        "hair_color": sheet.hair_color,
        "hair_style": sheet.hair_style,
        "ink_color": sheet.ink_color,
        "face_mode": sheet.face_mode,
        "allow_blush": sheet.allow_blush,
        "allow_eye_highlights": sheet.allow_eye_highlights,
        "outfit_primary": outfit.primary_color,
        "outfit_secondary": outfit.secondary_color,
        "accessories": list(outfit.accessories),
        "immutable_traits": list(sheet.immutable_traits),
    }

    return RigPose(
        character_id=sheet.character_id,
        outfit_id=resolved_outfit,
        angle=angle,
        dimensions=dim,
        style_tokens=style_tokens,
        joints=joints,
        expression=expression,
        gaze_x=gaze_x,
        gaze_y=gaze_y,
        blink=blink,
        layer_order=_angle_layer_order(angle),
    )


def validate_rig_consistency(poses: list[RigPose]) -> list[str]:
    """Verify multiple angles/poses share identical anatomical identity and colors."""
    if not poses:
        return []
    ref = poses[0]
    issues: list[str] = []
    for p in poses[1:]:
        if p.character_id != ref.character_id:
            issues.append(f"character_id mismatch: {p.character_id} != {ref.character_id}")
        if p.dimensions.head_height != ref.dimensions.head_height:
            issues.append(f"head_height drift on {p.angle}: {p.dimensions.head_height} != {ref.dimensions.head_height}")
        if p.dimensions.head_width != ref.dimensions.head_width:
            issues.append(f"head_width drift on {p.angle}: {p.dimensions.head_width} != {ref.dimensions.head_width}")
        if p.dimensions.leg_length != ref.dimensions.leg_length:
            issues.append(f"leg_length drift on {p.angle}: {p.dimensions.leg_length} != {ref.dimensions.leg_length}")
        if p.dimensions.max_arm_length != ref.dimensions.max_arm_length:
            issues.append(f"max_arm_length drift on {p.angle}")
        for key in ("skin_color", "hair_color", "ink_color", "face_mode", "outfit_primary"):
            if p.style_tokens.get(key) != ref.style_tokens.get(key):
                issues.append(f"style token '{key}' drift on {p.angle}")
    return issues
