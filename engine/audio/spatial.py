"""Spatial audio placement and acoustic environment filtering.

Converts scene/camera geometry into stereo pan (``-1..+1``), distance gain
attenuation, distance low-pass cutoff, and acoustic space treatment
(``open_space``, ``room_reverb``, ``behind_door``, ``behind_wall``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from engine.audio.adapter import convolve_st, lp, make_ir, pan, st

AcousticSpace = Literal["open_space", "room_reverb", "behind_door", "behind_wall"]


@dataclass(frozen=True)
class SpatialParams:
    """Computed spatial placement for a sound event relative to the camera."""

    pan: float  # -1 (left) .. +1 (right)
    distance_m: float
    gain: float
    lp_cutoff_hz: float
    acoustic_space: AcousticSpace = "room_reverb"


_ACOUSTIC_PRESETS: dict[AcousticSpace, dict[str, float]] = {
    "open_space": {"lp_hz": 16000.0, "wet": 0.08, "rt60": 0.35, "gain": 1.0},
    "room_reverb": {"lp_hz": 12000.0, "wet": 0.22, "rt60": 0.62, "gain": 1.0},
    "behind_door": {"lp_hz": 920.0, "wet": 0.26, "rt60": 0.48, "gain": 0.68},
    "behind_wall": {"lp_hz": 480.0, "wet": 0.30, "rt60": 0.52, "gain": 0.46},
}

_IR_CACHE: dict[AcousticSpace, np.ndarray] = {}


def _get_ir(space: AcousticSpace) -> np.ndarray:
    if space not in _IR_CACHE:
        cfg = _ACOUSTIC_PRESETS[space]
        seed = {"open_space": 17, "room_reverb": 29, "behind_door": 43, "behind_wall": 59}[space]
        _IR_CACHE[space] = make_ir(cfg["rt60"], seed=seed, length=min(1.1, cfg["rt60"] * 1.4), pre=0.01)
    return _IR_CACHE[space]


def compute_spatial_params(
    *,
    source_x: float = 0.0,
    camera_x: float = 0.0,
    distance_m: float = 1.5,
    acoustic_space: AcousticSpace = "room_reverb",
    pan_spread: float = 3.0,
) -> SpatialParams:
    """Compute stereo pan, attenuation, and low-pass cutoff from positions."""
    dx = source_x - camera_x
    p = float(np.clip(dx / max(pan_spread, 0.2), -1.0, 1.0))
    d = max(0.5, float(distance_m))
    # Gentle inverse-distance curve so distant events remain audible but clearly receding
    dist_gain = float(np.clip(1.0 / (1.0 + 0.32 * (d - 1.0)), 0.14, 1.0))
    # Air absorption + perceptual distance darkening
    dist_lp = float(np.clip(18000.0 * np.exp(-0.21 * (d - 1.0)), 1400.0, 18000.0))
    space_cfg = _ACOUSTIC_PRESETS.get(acoustic_space, _ACOUSTIC_PRESETS["room_reverb"])
    return SpatialParams(
        pan=round(p, 4),
        distance_m=round(d, 3),
        gain=round(dist_gain * space_cfg["gain"], 4),
        lp_cutoff_hz=round(min(dist_lp, space_cfg["lp_hz"]), 1),
        acoustic_space=acoustic_space,
    )


def apply_spatial(mono: np.ndarray, params: SpatialParams) -> np.ndarray:
    """Apply distance low-pass, stereo pan, acoustic reverb tail, and attenuation."""
    if len(mono) == 0:
        return np.zeros((2, 0), dtype=np.float64)
    filtered = lp(mono, params.lp_cutoff_hz, order=2)
    stereo = pan(filtered, params.pan)
    cfg = _ACOUSTIC_PRESETS.get(params.acoustic_space, _ACOUSTIC_PRESETS["room_reverb"])
    if cfg["wet"] > 0.0:
        wet = convolve_st(stereo, _get_ir(params.acoustic_space))
        stereo = stereo * (1.0 - cfg["wet"] * 0.45) + wet * cfg["wet"]
    return st(stereo) * params.gain
