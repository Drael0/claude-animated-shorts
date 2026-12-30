"""Story-independent 2D vector character rig, turntable preview, motion, and optional viseme."""

from .rig import (
    CANONICAL_CANVAS_H,
    CANONICAL_CANVAS_W,
    CANONICAL_SOLE_Y,
    RigDimensions,
    RigPose,
    build_base_rig,
    compute_dimensions,
    validate_rig_consistency,
)

__all__ = [
    "CANONICAL_CANVAS_H",
    "CANONICAL_CANVAS_W",
    "CANONICAL_SOLE_Y",
    "RigDimensions",
    "RigPose",
    "build_base_rig",
    "compute_dimensions",
    "validate_rig_consistency",
]
