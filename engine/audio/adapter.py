"""Legacy DSP & instrument adapter for ``engine/audio``.

Directly reuses ``templates/audio/dsp.py`` and ``templates/audio/instruments.py``
without modifying any file under ``templates/``. Also provides duration-agnostic
versions of the ``duck_db`` envelope and 4x-oversampled look-ahead ``limiter``
from ``templates/audio/mix.py`` (since legacy ``mix.py`` binds module-level ``T.DUR``
to the Bridge project).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy import ndimage, signal

_REPO_ROOT = Path(__file__).resolve().parents[2]
_LEGACY_AUDIO_DIR = str(_REPO_ROOT / "templates" / "audio")
if _LEGACY_AUDIO_DIR not in sys.path:
    sys.path.insert(0, _LEGACY_AUDIO_DIR)

import dsp as legacy_dsp  # noqa: E402
import instruments as legacy_instruments  # noqa: E402

SR: int = legacy_dsp.SR
TAU: float = legacy_dsp.TAU

# Re-exported pure DSP utilities from templates/audio/dsp.py
ns = legacy_dsp.ns
tt = legacy_dsp.tt
dbg = legacy_dsp.dbg
rng = legacy_dsp.rng
lp = legacy_dsp.lp
hp = legacy_dsp.hp
bp = legacy_dsp.bp
peq = legacy_dsp.peq
shelf = legacy_dsp.shelf
reson = legacy_dsp.reson
resbank = legacy_dsp.resbank
colored = legacy_dsp.colored
smooth_noise = legacy_dsp.smooth_noise
ramp = legacy_dsp.ramp
fades = legacy_dsp.fades
modal = legacy_dsp.modal
pan = legacy_dsp.pan
st = legacy_dsp.st
place = legacy_dsp.place
widen = legacy_dsp.widen
make_ir = legacy_dsp.make_ir
convolve_st = legacy_dsp.convolve_st
integrated = legacy_dsp.integrated
momentary = legacy_dsp.momentary
momentary_max = legacy_dsp.momentary_max
short_term = legacy_dsp.short_term
lra = legacy_dsp.lra
true_peak = legacy_dsp.true_peak
norm_to = legacy_dsp.norm_to
read_wav = legacy_dsp.read_wav
write_wav = legacy_dsp.write_wav

# Re-exported synthesized instruments from templates/audio/instruments.py
m2f = legacy_instruments.m2f
brass = legacy_instruments.brass
glock = legacy_instruments.glock
vibes = legacy_instruments.vibes
musicbox = legacy_instruments.musicbox
triangle = legacy_instruments.triangle
fife = legacy_instruments.fife
cymbal = legacy_instruments.cymbal
timpani = legacy_instruments.timpani
brush = legacy_instruments.brush
pluck = legacy_instruments.pluck
pad = legacy_instruments.pad


def lufs(x: np.ndarray) -> float:
    """Return integrated loudness in LUFS, or ``-99.0`` for silence."""
    val = float(integrated(x))
    return val if np.isfinite(val) else -99.0


def resample_to_sr(x: np.ndarray, src_sr: int, dst_sr: int = SR) -> np.ndarray:
    """Resample mono ``(n,)`` or stereo ``(c, n)`` audio array to ``dst_sr``."""
    if src_sr == dst_sr:
        return x
    from math import gcd

    g = gcd(int(src_sr), int(dst_sr))
    up = int(dst_sr) // g
    down = int(src_sr) // g
    return signal.resample_poly(x, up, down, axis=-1)


def load_audio_mono(path: str | os.PathLike[str], target_sr: int = SR) -> np.ndarray:
    """Load a WAV file (or convert via ffmpeg if needed) as float64 mono at ``target_sr``."""
    p = str(path)
    if p.lower().endswith(".wav"):
        data, sr = read_wav(p)
        mono = data[0] if data.shape[0] == 1 else data.mean(axis=0)
        return resample_to_sr(mono, sr, target_sr)

    # Fallback: decode arbitrary audio container to mono 16-bit PCM via ffmpeg
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        p,
        "-ac",
        "1",
        "-ar",
        str(target_sr),
        "-f",
        "s16le",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    return np.frombuffer(proc.stdout, dtype="<i2").astype(np.float64) / 32768.0


def speech_spans(words: list[dict[str, Any]], merge_gap_s: float = 0.30) -> list[tuple[float, float]]:
    """Merge word-timing entries ``[{s, e, ...}]`` into contiguous speech spans."""
    spans: list[list[float]] = []
    for w in words:
        s, e = float(w["s"]), float(w["e"])
        if spans and s - spans[-1][1] < merge_gap_s:
            spans[-1][1] = max(spans[-1][1], e)
        else:
            spans.append([s, e])
    return [(a, b) for a, b in spans]


def detect_speech_spans_from_audio(
    mono: np.ndarray,
    sr: int = SR,
    threshold_db: float = -34.0,
    window_s: float = 0.05,
    merge_gap_s: float = 0.25,
) -> list[tuple[float, float]]:
    """Estimate active speech spans directly from narrator audio energy when timings are absent."""
    n = len(mono)
    win = max(1, int(round(window_s * sr)))
    if n == 0:
        return []
    thr = dbg(threshold_db)
    spans: list[list[float]] = []
    for i in range(0, n, win):
        seg = mono[i : i + win]
        rms = float(np.sqrt(np.mean(seg * seg) + 1e-18))
        if rms >= thr:
            s = i / sr
            e = min(n, i + win) / sr
            if spans and s - spans[-1][1] < merge_gap_s:
                spans[-1][1] = max(spans[-1][1], e)
            else:
                spans.append([s, e])
    return [(a, b) for a, b in spans]


def duck_db(
    spans: list[tuple[float, float]],
    total_samples: int,
    depth_db: float = -4.5,
    pre_s: float = 0.08,
    post_s: float = 0.14,
    att_s: float = 0.07,
    rel_s: float = 0.45,
) -> np.ndarray:
    """Duration-agnostic ducking gain curve (in dB) adapted from ``templates/audio/mix.py``."""
    ctrl = 1000
    dur = total_samples / SR
    nc = int(dur * ctrl) + 2
    va = np.zeros(nc, dtype=np.float64)
    for s, e in spans:
        a = max(0, int((s - pre_s) * ctrl))
        b = min(nc, int((e + post_s) * ctrl))
        if b > a:
            va[a:b] = 1.0
    ka = 1.0 - np.exp(-1.0 / (max(att_s, 1e-4) * ctrl))
    kr = 1.0 - np.exp(-1.0 / (max(rel_s, 1e-4) * ctrl))
    env = np.zeros(nc, dtype=np.float64)
    cur = 0.0
    for i in range(nc):
        tgt = va[i]
        cur += (tgt - cur) * (ka if tgt > cur else kr)
        env[i] = cur
    return np.interp(np.arange(total_samples) / SR, np.arange(nc) / ctrl, depth_db * env)


def limiter(
    x: np.ndarray,
    ceil_db: float = -1.2,
    look_s: float = 0.003,
    rel_s: float = 0.08,
) -> tuple[np.ndarray, np.ndarray]:
    """4x-oversampled look-ahead limiter adapted from ``templates/audio/mix.py``."""
    x_st = st(x)
    c = dbg(ceil_db)
    n = x_st.shape[1]
    if n == 0:
        return x_st, np.ones(0, dtype=np.float64)
    up = np.abs(signal.resample_poly(x_st, 4, 1, axis=-1)).max(axis=0)
    pk = np.pad(up, (0, max(0, 4 * n - len(up))))[: 4 * n].reshape(n, 4).max(axis=1)
    gr = np.minimum(1.0, c / np.maximum(pk, 1e-12))
    la = max(1, ns(look_s))
    g1 = ndimage.minimum_filter1d(gr, 2 * la + 1, mode="nearest")
    g2 = g1.copy()
    idx = np.flatnonzero(g1 < 1.0)
    if len(idx):
        kr = 1.0 - np.exp(-1.0 / (max(rel_s, 1e-4) * SR))
        gap = ns(rel_s * 8.0)
        brk = np.flatnonzero(np.diff(idx) > gap)
        starts = np.concatenate([[idx[0]], idx[brk + 1]])
        ends = np.concatenate([idx[brk], [idx[-1]]])
        for a, b_ in zip(starts, ends):
            e = min(n, b_ + gap)
            seg = g1[a:e]
            out = np.empty(len(seg), dtype=np.float64)
            g = 1.0
            for k in range(len(seg)):
                g = min(seg[k], g + (1.0 - g) * kr)
                out[k] = g
            g2[a:e] = out
    g3 = ndimage.uniform_filter1d(g2, 2 * la + 1, mode="nearest")
    g3 = np.minimum(g3, 1.0)
    return x_st * g3[None, :], g3


def ffmpeg_ebur128(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Run ``ffmpeg ebur128=peak=true`` and parse integrated LUFS, LRA, and true-peak."""
    result: dict[str, Any] = {"raw": "", "integrated_lufs": None, "lra_lu": None, "true_peak_dbtp": None}
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
            capture_output=True,
            text=True,
            timeout=180,
        )
        txt = proc.stderr
        idx = txt.rfind("Summary:")
        summary = txt[idx:] if idx >= 0 else txt[-1500:]
        result["raw"] = summary.strip()
        for line in summary.splitlines():
            s = line.strip()
            if s.startswith("I:") and "LUFS" in s:
                parts = s.split()
                result["integrated_lufs"] = float(parts[1])
            elif s.startswith("LRA:") and "LU" in s:
                parts = s.split()
                result["lra_lu"] = float(parts[1])
            elif s.startswith("Peak:") and "dBFS" in s:
                parts = s.split()
                result["true_peak_dbtp"] = float(parts[1])
    except Exception as exc:  # noqa: BLE001
        result["raw"] = f"ffmpeg ebur128 failed: {exc}"
    return result
