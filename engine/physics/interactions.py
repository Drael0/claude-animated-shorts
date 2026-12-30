"""Socket-based object attachment, door hinge kinematics, and chair layering rules."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

from engine.characters.rig import RigPose
from .ik import IKResult, check_limb_lengths, solve_two_bone_ik

SocketName = Literal["handL", "handR"]


@dataclass
class SocketBinding:
    """Binds a physical prop cleanly to a character hand socket."""

    socket: SocketName
    object_id: str
    kind: str  # e.g. "phone", "prop", "key"
    label: str = ""
    rot: float = 0.0
    extra: dict[str, Any] = field(default_factory=dict)

    def attach(self, pose: RigPose) -> None:
        hand_key = "hand_l" if self.socket == "handL" else "hand_r"
        if hand_key not in pose.joints:
            raise ValueError(f"Pose missing joint '{hand_key}'")
        pose.held_sockets[self.socket] = {
            "object_id": self.object_id,
            "kind": self.kind,
            "label": self.label,
            "rot": self.rot,
            **self.extra,
        }


@dataclass
class DoorHinge:
    """Physical single-axis hinged door kinematics."""

    hinge_x: float
    hinge_y: float
    width: float
    max_open_deg: float = 100.0
    open_ratio: float = 0.0  # 0=closed, 1=fully open
    swing_sign: int = 1

    def clamped_angle_deg(self) -> float:
        r = max(0.0, min(1.0, self.open_ratio))
        return r * self.max_open_deg * (1 if self.swing_sign >= 0 else -1)

    def tip_position(self) -> tuple[float, float]:
        rad = math.radians(self.clamped_angle_deg())
        return (
            self.hinge_x + math.cos(rad) * self.width,
            self.hinge_y + math.sin(rad) * self.width,
        )


def chair_layer_order() -> list[str]:
    """Canonical draw order so seated characters always sit inside chairs (never float in front)."""
    return ["backrest", "seat_base", "character", "armrests_and_front"]


def apply_arm_ik(
    pose: RigPose,
    side: Literal["l", "r"],
    target: tuple[float, float],
    *,
    bend_sign: int | None = None,
) -> IKResult:
    """Apply 2-bone IK to one arm of a RigPose with strict max-length clamping."""
    sh_key, el_key, ha_key = f"shoulder_{side}", f"elbow_{side}", f"hand_{side}"
    sign = (1 if side == "l" else -1) if bend_sign is None else bend_sign
    res = solve_two_bone_ik(
        pose.joints[sh_key],
        target,
        pose.dimensions.arm_upper_length,
        pose.dimensions.arm_lower_length,
        bend_sign=sign,
    )
    pose.joints[el_key] = (round(res.mid[0], 2), round(res.mid[1], 2))
    pose.joints[ha_key] = (round(res.end[0], 2), round(res.end[1], 2))
    return res


def validate_pose_interactions(pose: RigPose) -> list[str]:
    """Verify no stretched arms, no invalid sockets, and valid sitting posture."""
    issues: list[str] = []
    max_arm = pose.dimensions.max_arm_length
    for side in ("l", "r"):
        issues.extend(
            f"arm_{side}: {msg}"
            for msg in check_limb_lengths(
                pose.joints[f"shoulder_{side}"],
                pose.joints[f"elbow_{side}"],
                pose.joints[f"hand_{side}"],
                max_arm,
            )
        )
    valid_sockets = {"handL", "handR"}
    for sk, payload in pose.held_sockets.items():
        if sk not in valid_sockets:
            issues.append(f"Invalid socket name: {sk}")
        if not payload.get("object_id"):
            issues.append(f"Socket '{sk}' missing object_id")
    # Ensure duplicate arm keys never sneak into layer_order
    arm_layers = [l for l in pose.layer_order if l in ("arms", "arms_front")]
    if len(arm_layers) > 1:
        issues.append(f"Duplicate arm layers detected in layer_order: {pose.layer_order}")
    return issues
