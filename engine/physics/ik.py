"""Analytic 2-bone IK solver with strict max-length clamping."""

from __future__ import annotations

import math
from dataclasses import dataclass

Point2D = tuple[float, float]


@dataclass(frozen=True)
class IKResult:
    root: Point2D
    mid: Point2D
    end: Point2D
    clamped: bool
    segment_1_len: float
    segment_2_len: float


def solve_two_bone_ik(
    root: Point2D,
    target: Point2D,
    len1: float,
    len2: float,
    *,
    bend_sign: int = 1,
    eps: float = 1e-4,
) -> IKResult:
    """Solve 2D two-bone IK while guaranteeing the limb never stretches past ``len1 + len2``."""
    if len1 <= 0 or len2 <= 0:
        raise ValueError("Bone lengths must be positive.")

    dx = target[0] - root[0]
    dy = target[1] - root[1]
    raw_dist = math.hypot(dx, dy)
    max_reach = len1 + len2 - eps
    min_reach = abs(len1 - len2) + eps

    clamped = False
    dist = raw_dist
    if dist > max_reach:
        dist = max_reach
        clamped = True
    elif dist < min_reach:
        dist = min_reach
        clamped = True

    base_angle = math.atan2(dy, dx) if raw_dist > 1e-9 else 0.0
    cos_a = max(-1.0, min(1.0, (len1 * len1 + dist * dist - len2 * len2) / (2.0 * len1 * dist)))
    angle_a = math.acos(cos_a)
    sign = 1.0 if bend_sign >= 0 else -1.0
    shoulder_angle = base_angle + sign * angle_a

    mid = (
        root[0] + math.cos(shoulder_angle) * len1,
        root[1] + math.sin(shoulder_angle) * len1,
    )
    end = (
        root[0] + math.cos(base_angle) * dist,
        root[1] + math.sin(base_angle) * dist,
    )
    s1 = math.hypot(mid[0] - root[0], mid[1] - root[1])
    s2 = math.hypot(end[0] - mid[0], end[1] - mid[1])
    return IKResult(root=root, mid=mid, end=end, clamped=clamped, segment_1_len=s1, segment_2_len=s2)


def check_limb_lengths(
    root: Point2D,
    mid: Point2D,
    end: Point2D,
    max_total_length: float,
    *,
    tolerance: float = 0.5,
) -> list[str]:
    """Return error strings if total articulated reach or straight distance exceeds limit."""
    s1 = math.hypot(mid[0] - root[0], mid[1] - root[1])
    s2 = math.hypot(end[0] - mid[0], end[1] - mid[1])
    direct = math.hypot(end[0] - root[0], end[1] - root[1])
    issues: list[str] = []
    if s1 + s2 > max_total_length + tolerance:
        issues.append(f"Articulated limb stretched: {s1 + s2:.2f} > {max_total_length:.2f}")
    if direct > max_total_length + tolerance:
        issues.append(f"Direct limb reach exceeded: {direct:.2f} > {max_total_length:.2f}")
    return issues
