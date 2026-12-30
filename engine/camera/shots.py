"""Parameterized cinematography camera library (story-independent).

Supports all 11 shot types as configurable tools rather than rigid templates:
establishing, wide, medium, closeup, extreme_closeup, ots, tracking, pov,
low_angle, high_angle, insert.

Also supports intentionally locked-off static cameras, smooth push-in/pull-out/
pan/tracking moves, rack focus transitions, controlled decaying impact shakes,
and shot transition specs.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from engine.schema.types import ShotType

ALL_SHOT_TYPES: tuple[ShotType, ...] = (
    "establishing",
    "wide",
    "medium",
    "closeup",
    "extreme_closeup",
    "ots",
    "tracking",
    "pov",
    "low_angle",
    "high_angle",
    "insert",
)

CameraMotion = Literal["static", "push_in", "pull_out", "pan_left", "pan_right", "track", "drift"]
TransitionKind = Literal["cut", "crossfade", "flash", "match_cut"]


def _smootherstep(u: float) -> float:
    x = max(0.0, min(1.0, u))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


@dataclass
class RackFocus:
    """Smooth depth-of-field focus shift across normalized shot time ``u`` (0..1)."""

    start_distance_m: float
    end_distance_m: float
    start_u: float = 0.25
    end_u: float = 0.75
    blur_strength: float = 0.45  # 0=sharp, 1=strong shallow DOF

    def distance_at(self, u: float) -> float:
        if self.end_u <= self.start_u:
            return self.end_distance_m
        k = _smootherstep((u - self.start_u) / (self.end_u - self.start_u))
        return self.start_distance_m + (self.end_distance_m - self.start_distance_m) * k


@dataclass
class ImpulseShake:
    """Controlled decaying impact shake (flips sign per frame, never random handheld jitter)."""

    start_u: float = 0.0
    duration_u: float = 0.20
    amplitude_px: float = 12.0
    frequency_hz: float = 24.0

    def offset_at(self, u: float, shot_duration_s: float) -> tuple[float, float]:
        if self.duration_u <= 0 or u < self.start_u or u > self.start_u + self.duration_u:
            return (0.0, 0.0)
        local_u = (u - self.start_u) / self.duration_u
        decay = (1.0 - local_u) ** 2
        t = local_u * self.duration_u * max(0.1, shot_duration_s)
        sign = 1.0 if int(t * self.frequency_hz) % 2 == 0 else -1.0
        amp = self.amplitude_px * decay
        return (round(sign * amp, 3), round(-sign * amp * 0.45, 3))


@dataclass
class TransitionSpec:
    """Visual transition linking the previous shot into this shot."""

    kind: TransitionKind = "cut"
    duration_s: float = 0.0
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CameraSpec:
    """Parameterized camera setup for a single shot (shared by 3D & 2D preview backends)."""

    shot_type: ShotType
    motion: CameraMotion = "static"
    zoom_start: float = 1.0
    zoom_end: float = 1.0
    pan_x_start: float = 0.0
    pan_x_end: float = 0.0
    pan_y_start: float = 0.0
    pan_y_end: float = 0.0
    tilt_deg: float = 0.0  # negative = low angle looking up, positive = high angle looking down
    roll_deg: float = 0.0
    fov_deg: float = 40.0
    focus_subject: str | None = None
    rack_focus: RackFocus | None = None
    dof_blur: float = 0.0
    shake: ImpulseShake | None = None
    foreground_occlusion: float = 0.0  # e.g. OTS shoulder silhouette factor (0..1)
    rationale: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CameraSample:
    """Evaluated camera transform at normalized time ``u`` (0..1)."""

    zoom: float
    pan_x: float
    pan_y: float
    tilt_deg: float
    roll_deg: float
    fov_deg: float
    focus_distance_m: float
    dof_blur: float
    shake_x: float
    shake_y: float


# Default starting parameters per shot type (all overridable per shot)
_SHOT_DEFAULTS: dict[ShotType, dict[str, Any]] = {
    "establishing":    {"zoom": 0.78, "fov": 52.0, "tilt": -3.0,  "dof": 0.0,  "pan_y": -18.0},
    "wide":            {"zoom": 0.90, "fov": 46.0, "tilt": 0.0,   "dof": 0.05, "pan_y": 0.0},
    "medium":          {"zoom": 1.15, "fov": 40.0, "tilt": 0.0,   "dof": 0.18, "pan_y": 24.0},
    "closeup":         {"zoom": 1.62, "fov": 34.0, "tilt": 0.0,   "dof": 0.48, "pan_y": 115.0},
    "extreme_closeup": {"zoom": 2.25, "fov": 28.0, "tilt": 0.0,   "dof": 0.65, "pan_y": 148.0},
    "ots":             {"zoom": 1.28, "fov": 38.0, "tilt": 0.0,   "dof": 0.35, "pan_x": -36.0, "pan_y": 42.0, "fg": 0.85},
    "tracking":        {"zoom": 1.18, "fov": 42.0, "tilt": 0.0,   "dof": 0.22, "pan_x": -65.0, "pan_y": 18.0},
    "pov":             {"zoom": 1.22, "fov": 50.0, "tilt": 0.0,   "dof": 0.25, "pan_y": 35.0},
    "low_angle":       {"zoom": 1.14, "fov": 44.0, "tilt": -14.0, "dof": 0.20, "pan_y": -40.0},
    "high_angle":      {"zoom": 1.06, "fov": 46.0, "tilt": 16.0,  "dof": 0.12, "pan_y": 58.0},
    "insert":          {"zoom": 1.85, "fov": 32.0, "tilt": 4.0,   "dof": 0.58, "pan_x": 62.0,  "pan_y": -10.0},
}


def build_shot_camera(
    shot_type: ShotType,
    *,
    motion: CameraMotion = "static",
    intensity: float = 0.5,
    focus_subject: str | None = None,
    zoom_override: float | None = None,
    pan_offset: tuple[float, float] = (0.0, 0.0),
    tilt_override: float | None = None,
    roll_deg: float = 0.0,
    dof_override: float | None = None,
    rack_focus: RackFocus | None = None,
    shake: ImpulseShake | None = None,
    rationale: str = "",
) -> CameraSpec:
    """Create a parameterized CameraSpec for any supported shot type."""
    if shot_type not in _SHOT_DEFAULTS:
        raise ValueError(f"Unsupported shot_type: {shot_type!r}")
    base = _SHOT_DEFAULTS[shot_type]
    z0 = zoom_override if zoom_override is not None else base["zoom"]
    px0 = base.get("pan_x", 0.0) + pan_offset[0]
    py0 = base.get("pan_y", 0.0) + pan_offset[1]
    z1, px1, py1 = z0, px0, py0
    span = 0.06 + 0.12 * max(0.0, min(1.0, intensity))

    if motion == "push_in":
        z1 = round(z0 * (1.0 + span), 4)
    elif motion == "pull_out":
        z1 = round(z0 * max(0.7, 1.0 - span), 4)
    elif motion == "pan_left":
        px1 = round(px0 - (70.0 + 70.0 * intensity), 2)
    elif motion == "pan_right":
        px1 = round(px0 + (70.0 + 70.0 * intensity), 2)
    elif motion == "track":
        px1 = round(px0 + (120.0 + 80.0 * intensity), 2)
        z1 = round(z0 * 1.04, 4)
    elif motion == "drift":
        px1 = round(px0 + 22.0, 2)
        py1 = round(py0 - 12.0, 2)
        z1 = round(z0 * 1.025, 4)
    # "static" intentionally keeps start == end!

    return CameraSpec(
        shot_type=shot_type,
        motion=motion,
        zoom_start=z0,
        zoom_end=z1,
        pan_x_start=px0,
        pan_x_end=px1,
        pan_y_start=py0,
        pan_y_end=py1,
        tilt_deg=tilt_override if tilt_override is not None else base["tilt"],
        roll_deg=roll_deg,
        fov_deg=base["fov"],
        focus_subject=focus_subject,
        rack_focus=rack_focus,
        dof_blur=dof_override if dof_override is not None else base["dof"],
        shake=shake,
        foreground_occlusion=base.get("fg", 0.0),
        rationale=rationale,
    )


def sample_camera(spec: CameraSpec, u: float, *, shot_duration_s: float = 3.0) -> CameraSample:
    """Evaluate camera transform, rack focus, and optional impact shake at normalized time ``u``."""
    k = _smootherstep(u) if spec.motion != "static" else 0.0
    zoom = spec.zoom_start + (spec.zoom_end - spec.zoom_start) * k
    pan_x = spec.pan_x_start + (spec.pan_x_end - spec.pan_x_start) * k
    pan_y = spec.pan_y_start + (spec.pan_y_end - spec.pan_y_start) * k
    focus_d = spec.rack_focus.distance_at(u) if spec.rack_focus else 4.0
    sx, sy = spec.shake.offset_at(u, shot_duration_s) if spec.shake else (0.0, 0.0)
    return CameraSample(
        zoom=round(zoom, 4),
        pan_x=round(pan_x, 3),
        pan_y=round(pan_y, 3),
        tilt_deg=spec.tilt_deg,
        roll_deg=spec.roll_deg,
        fov_deg=spec.fov_deg,
        focus_distance_m=round(focus_d, 3),
        dof_blur=spec.dof_blur,
        shake_x=sx,
        shake_y=sy,
    )
