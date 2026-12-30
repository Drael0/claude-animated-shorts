"""Optional lip-sync viseme mapper (OFF by default).

Respects the single-narrator rule: even when enabled, characters keep their
mouth closed unless ``is_speaking=True`` is explicitly set for that character.
"""

from __future__ import annotations

from dataclasses import dataclass

from engine.characters.rig import RigPose

VISEME_SHAPES = ("closed", "open_round", "open_wide", "wide_smile")


@dataclass
class VisemeConfig:
    enabled: bool = False  # OFF by default per Phase 2 rule
    energy_threshold: float = 0.18
    wide_threshold: float = 0.58


def viseme_from_energy(
    amplitude: float,
    *,
    is_speaking: bool = False,
    config: VisemeConfig | None = None,
) -> str:
    """Map normalized speech amplitude (0..1) to a simple viseme mouth shape."""
    cfg = config or VisemeConfig()
    if not cfg.enabled or not is_speaking:
        return "closed"
    if amplitude >= cfg.wide_threshold:
        return "open_wide"
    if amplitude >= cfg.energy_threshold:
        return "open_round"
    return "closed"


def apply_viseme(
    pose: RigPose,
    amplitude: float,
    *,
    is_speaking: bool = False,
    config: VisemeConfig | None = None,
) -> RigPose:
    """Update pose.mouth_viseme while guaranteeing non-speaking characters stay silent."""
    cfg = config or VisemeConfig()
    pose.is_speaking = bool(cfg.enabled and is_speaking)
    pose.mouth_viseme = viseme_from_energy(amplitude, is_speaking=is_speaking, config=cfg)
    return pose
