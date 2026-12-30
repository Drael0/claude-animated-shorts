"""Emotion-driven procedural music score reusing ``templates/audio/instruments.py``.

Key features:
- Supports ``tension``, ``relief``, ``sadness``, ``mystery``, ``action``, and ``none``.
- Seeded key/tempo/voicing variation prevents reusing identical music across projects.
- Explicit silence holds, music dropouts, and short stings.
- Music is NOT forced onto every scene; silent beats stay silent.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from engine.audio.adapter import (
    SR,
    cymbal,
    fades,
    m2f,
    pad,
    place,
    pluck,
    rng,
    st,
    timpani,
    vibes,
)

EmotionName = Literal["tension", "relief", "sadness", "mystery", "action", "none"]

_CHORD_INTERVALS: dict[EmotionName, list[list[int]]] = {
    "tension": [[0, 3, 6], [0, 1, 7], [-2, 3, 6]],
    "relief": [[0, 4, 7, 11], [5, 9, 12], [7, 11, 14]],
    "sadness": [[0, 3, 7], [-4, 0, 3], [-2, 2, 5]],
    "mystery": [[0, 3, 7, 10], [-1, 3, 6, 10], [2, 5, 9]],
    "action": [[0, 7, 12], [-2, 5, 10], [-4, 3, 8]],
    "none": [],
}


@dataclass
class MusicCue:
    """One music segment aligned to a scene or dramatic beat."""

    start_s: float
    end_s: float
    emotion: EmotionName = "none"
    intensity: float = 0.5  # 0..1
    dropout: bool = False
    sting_at_end: bool = False


def render_sting(emotion: EmotionName, *, seed: int = 1, intensity: float = 0.7) -> np.ndarray:
    """Render a short dramatic sting (1.2 s) using legacy synthesized instruments."""
    r = rng(seed)
    dur = 1.2
    buf = np.zeros((2, int(round(dur * SR))), dtype=np.float64)
    root = 45 + int(r.integers(-3, 5))
    if emotion in ("tension", "action"):
        hit = timpani(m2f(root - 12), vel=0.75 * intensity, r=r, dur=1.1)
        place(buf, st(hit), 0.0, gain=0.65)
        cym = cymbal(vel=0.35 * intensity, r=r, dur=1.1, bright=0.7)
        place(buf, st(cym), 0.0, gain=0.22)
    elif emotion == "mystery":
        vb = vibes(m2f(root + 24), vel=0.55 * intensity, r=r, dur=1.1)
        place(buf, st(vb), 0.0, gain=0.45)
    elif emotion in ("relief", "sadness"):
        vb = vibes(m2f(root + 19), vel=0.45 * intensity, r=r, dur=1.1)
        place(buf, st(vb), 0.0, gain=0.38)
    return fades(buf, 0.004, 0.18)


def render_score(
    cues: list[MusicCue],
    total_samples: int,
    *,
    seed: int = 101,
    base_root_midi: int | None = None,
) -> np.ndarray:
    """Render emotion-driven music cues with deterministic seeded variation."""
    r = rng(seed)
    buf = np.zeros((2, total_samples), dtype=np.float64)
    if total_samples == 0 or not cues:
        return buf

    # Project-specific tonal center so two different seeds never produce identical music
    root_midi = int(base_root_midi) if base_root_midi is not None else int(r.choice([45, 47, 48, 50, 52, 53, 55]))
    tempo_factor = float(r.uniform(0.86, 1.16))

    for idx, cue in enumerate(cues):
        if cue.dropout or cue.emotion == "none" or cue.end_s <= cue.start_s:
            continue
        dur = cue.end_s - cue.start_s
        chord_pool = _CHORD_INTERVALS.get(cue.emotion, [])
        if not chord_pool:
            continue
        chord = chord_pool[idx % len(chord_pool)]
        voicing_shift = int(r.choice([0, 12])) if cue.emotion in ("mystery", "relief") else 0
        freqs = [m2f(root_midi + iv + voicing_shift) for iv in chord]
        vel = float(np.clip(cue.intensity, 0.08, 1.0)) * 0.28
        warm_hz = {
            "tension": 640.0,
            "mystery": 780.0,
            "sadness": 560.0,
            "relief": 1150.0,
            "action": 1050.0,
        }.get(cue.emotion, 800.0)
        att = min(0.45, dur * 0.22)
        rel = min(0.55, dur * 0.25)
        bed = pad(freqs, max(0.2, dur - rel * 0.5), vel=vel, r=r, att=att, rel=rel, warm=warm_hz, detune=6.5)
        place(buf, bed, cue.start_s, gain=1.0)

        # Gentle rhythmic pulse for tension/action/mystery (tempo varies by seed)
        if cue.emotion in ("tension", "action", "mystery") and dur >= 1.0:
            step_s = (0.48 if cue.emotion == "action" else 0.92) * tempo_factor
            t = cue.start_s + 0.12
            p_i = 0
            while t < cue.end_s - 0.25:
                iv = chord[p_i % len(chord)]
                pl = pluck(m2f(root_midi + iv + 12), vel=0.35 * cue.intensity, r=r, dur=min(0.75, step_s * 1.1))
                place(buf, st(pl), t, gain=0.20)
                t += step_s
                p_i += 1

        if cue.sting_at_end:
            sting_t = max(cue.start_s, cue.end_s - 0.65)
            place(buf, render_sting(cue.emotion, seed=seed + idx * 17, intensity=cue.intensity), sting_t, gain=0.55)

    return buf
