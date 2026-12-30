"""Single-narrator architecture and subtle non-destructive voice FX.

Mandatory invariants:
- Exactly ONE main narrator audio file per episode.
- Other characters' dialogue is voiced by the same narrator.
- Extra TTS voices are strictly rejected when ``single_narrator_only=True``.
- Optional subtle acoustic treatments (``phone``, ``behind_door``,
  ``distant_room``) may be applied to segments of that same narrator track.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

import numpy as np

from engine.audio.adapter import SR, bp, convolve_st, lp, make_ir, load_audio_mono, st
from engine.schema.types import EpisodeBrief, ProjectSettings

NarratorFXPreset = Literal["none", "phone", "behind_door", "distant_room"]


class SingleNarratorViolationError(ValueError):
    """Raised when an episode violates the single-narrator policy."""


@dataclass
class NarratorFXSegment:
    """Optional acoustic treatment applied to a slice of the single narrator track."""

    start_s: float
    end_s: float
    preset: NarratorFXPreset = "none"


def validate_single_narrator(brief: EpisodeBrief, project: ProjectSettings) -> None:
    """Enforce the single-narrator policy before any audio is processed."""
    if not brief.narrator_voice_path or not str(brief.narrator_voice_path).strip():
        raise SingleNarratorViolationError(
            "EpisodeBrief.narrator_voice_path is required; engine never synthesizes a replacement narrator."
        )
    if project.single_narrator_only and brief.extra_tts_voices:
        raise SingleNarratorViolationError(
            f"Single-narrator policy violated: extra_tts_voices={brief.extra_tts_voices!r} are forbidden."
        )


def _apply_fx_mono(seg: np.ndarray, preset: NarratorFXPreset, seed: int = 11) -> np.ndarray:
    if preset == "none" or len(seg) == 0:
        return st(seg)
    if preset == "phone":
        # Classic narrowband telephone bandpass + slight saturation
        y = bp(seg, 320.0, 3200.0, order=3)
        y = np.tanh(y * 1.45) / np.tanh(1.45)
        return st(y * 0.92)
    if preset == "behind_door":
        # Muffled low-pass + subtle short interior reflection
        y = lp(seg, 880.0, order=3)
        ir = make_ir(0.32, seed=seed, length=0.45, pre=0.008, hf=1.6, density_lp=2200.0)
        wet = convolve_st(y, ir)
        return st(y * 0.72) + wet * 0.28
    if preset == "distant_room":
        # Distance roll-off + small room tail
        y = lp(seg, 2400.0, order=2)
        ir = make_ir(0.72, seed=seed + 3, length=0.9, pre=0.014, hf=1.2, density_lp=4200.0)
        wet = convolve_st(y, ir)
        return st(y * 0.58) + wet * 0.42
    raise ValueError(f"Unknown narrator FX preset: {preset!r}")


def load_narrator_track(
    brief: EpisodeBrief,
    project: ProjectSettings,
    *,
    duration_s: float | None = None,
    start_offset_s: float = 0.0,
    fx_segments: list[NarratorFXSegment] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Load and validate the single narrator audio file.

    Returns ``(stereo_track, mono_track)`` at ``SR`` (48 kHz).
    """
    validate_single_narrator(brief, project)
    if not os.path.exists(brief.narrator_voice_path):
        raise FileNotFoundError(f"Narrator voice file not found: {brief.narrator_voice_path}")

    mono = load_audio_mono(brief.narrator_voice_path, target_sr=SR)
    if start_offset_s > 0:
        off = int(round(start_offset_s * SR))
        mono = mono[off:] if off < len(mono) else np.zeros(0, dtype=np.float64)

    if duration_s is not None:
        target_n = max(1, int(round(duration_s * SR)))
        if len(mono) >= target_n:
            mono = mono[:target_n].copy()
        else:
            padded = np.zeros(target_n, dtype=np.float64)
            padded[: len(mono)] = mono
            mono = padded

    stereo = st(mono.copy())
    if fx_segments:
        n = stereo.shape[1]
        for idx, fx in enumerate(fx_segments):
            if fx.preset == "none":
                continue
            a = max(0, int(round(fx.start_s * SR)))
            b = min(n, int(round(fx.end_s * SR)))
            if b <= a:
                continue
            processed = _apply_fx_mono(mono[a:b], fx.preset, seed=101 + idx)
            # Short 20 ms cosine crossfade at boundaries to prevent clicks
            fade_n = min(int(0.02 * SR), (b - a) // 2)
            if fade_n > 0:
                alpha = 0.5 - 0.5 * np.cos(np.pi * np.linspace(0.0, 1.0, fade_n))
                processed[:, :fade_n] = stereo[:, a : a + fade_n] * (1.0 - alpha) + processed[:, :fade_n] * alpha
                processed[:, -fade_n:] = processed[:, -fade_n:] * alpha[::-1] + stereo[:, b - fade_n : b] * (1.0 - alpha[::-1])
            stereo[:, a:b] = processed
    return stereo, mono
