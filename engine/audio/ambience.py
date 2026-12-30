"""Independently toggleable ambience and atmosphere layer generator.

Supports ``rain``, ``wind``, ``city``, ``room_hum``, ``forest``, ``machine``,
and ``indoor`` layers driven by location metadata and ``StyleProfile.audio_mood``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np

from engine.audio.adapter import SR, TAU, bp, colored, fades, hp, lp, rng, smooth_noise, widen

AmbienceLayerName = Literal["rain", "wind", "city", "room_hum", "forest", "machine", "indoor"]


@dataclass
class AmbienceLayerConfig:
    """Toggleable ambient bed layer with independent intensity."""

    name: AmbienceLayerName
    enabled: bool = True
    intensity: float = 0.5  # 0..1


def _synth_layer(name: AmbienceLayerName, n: int, seed: int) -> np.ndarray:
    r = rng(seed)
    t = np.arange(n) / SR
    if name == "rain":
        bed = bp(colored(n, r, slope=0.6), 900.0, 9500.0, order=2) * 0.55
        drops = bp(r.standard_normal(n), 2400.0, 7200.0, order=2)
        mask = (r.random(n) > 0.9985).astype(np.float64)
        patter = np.convolve(mask, np.exp(-np.arange(160) / 28.0), mode="same")
        mono = bed * (0.8 + 0.2 * smooth_noise(n, r, 0.35)) + drops * patter * 0.9
        return widen(mono * 0.16, r, ms=13.0, amount=0.65)
    if name == "wind":
        gust = 0.45 + 0.55 * (0.5 + 0.5 * smooth_noise(n, r, 0.28))
        raw = colored(n, r, slope=1.5)
        mono = bp(raw, 140.0, 920.0, order=2) * gust
        return widen(mono * 0.24, r, ms=15.0, amount=0.70)
    if name == "city":
        rumble = lp(colored(n, r, slope=1.9), 280.0, order=2) * 0.75
        wash = bp(colored(n, r, slope=1.0), 320.0, 1400.0, order=2) * 0.22
        swell = 0.75 + 0.25 * smooth_noise(n, r, 0.18)
        return widen((rumble + wash) * swell * 0.18, r, ms=12.0, amount=0.55)
    if name == "room_hum":
        hum = np.sin(TAU * 50.0 * t) * 0.25 + np.sin(TAU * 100.0 * t) * 0.14
        air = lp(colored(n, r, slope=1.8), 320.0, order=2) * 0.45
        return widen((hum + air) * 0.09, r, ms=9.0, amount=0.35)
    if name == "forest":
        breeze = bp(colored(n, r, slope=1.1), 500.0, 3200.0, order=2) * (0.55 + 0.45 * smooth_noise(n, r, 0.25)) * 0.35
        crick = np.sin(TAU * 4200.0 * t) * (0.5 + 0.5 * np.sin(TAU * 14.0 * t)) * 0.035
        return widen((breeze + crick) * 0.16, r, ms=14.0, amount=0.65)
    if name == "machine":
        motor = np.sin(TAU * 62.0 * t) * 0.35 + np.sin(TAU * 124.0 * t) * 0.20 + np.sin(TAU * 186.0 * t) * 0.08
        pulse = 0.8 + 0.2 * np.sin(TAU * 1.8 * t)
        hiss = bp(colored(n, r, slope=0.9), 300.0, 2200.0, order=2) * 0.18
        return widen((motor * pulse + hiss) * 0.14, r, ms=8.0, amount=0.35)
    if name == "indoor":
        tone = lp(colored(n, r, slope=1.7), 240.0, order=2) * 0.5
        air = hp(lp(colored(n, r, slope=1.0), 1200.0, order=1), 160.0, order=1) * 0.18
        return widen((tone + air) * 0.09, r, ms=10.0, amount=0.40)
    raise ValueError(f"Unknown ambience layer: {name!r}")


def suggest_layers_for_context(location_type: str, audio_mood: str = "neutral") -> list[AmbienceLayerConfig]:
    """Return sensible default toggleable layers for a location & mood."""
    loc = location_type.strip().lower()
    mood = audio_mood.strip().lower()
    layers: list[AmbienceLayerConfig] = []
    if any(k in loc for k in ("street", "exterior", "city", "outside")):
        layers.append(AmbienceLayerConfig("city", enabled=True, intensity=0.55))
        layers.append(AmbienceLayerConfig("wind", enabled=True, intensity=0.32))
    elif any(k in loc for k in ("forest", "wood", "park")):
        layers.append(AmbienceLayerConfig("forest", enabled=True, intensity=0.60))
        layers.append(AmbienceLayerConfig("wind", enabled=True, intensity=0.35))
    elif any(k in loc for k in ("elevator", "lift", "shaft", "engine", "factory")):
        layers.append(AmbienceLayerConfig("machine", enabled=True, intensity=0.42))
        layers.append(AmbienceLayerConfig("indoor", enabled=True, intensity=0.35))
    else:
        layers.append(AmbienceLayerConfig("indoor", enabled=True, intensity=0.45))
        layers.append(AmbienceLayerConfig("room_hum", enabled=True, intensity=0.38))

    if any(k in mood for k in ("noir", "rain", "thriller", "suspense", "gerilim")):
        layers.append(AmbienceLayerConfig("rain", enabled=False, intensity=0.45))
    return layers


def render_ambience(
    layers: list[AmbienceLayerConfig],
    total_samples: int,
    *,
    seed: int = 77,
    fade_s: float = 0.25,
) -> np.ndarray:
    """Render enabled ambience layers into a single stereo stem."""
    out = np.zeros((2, total_samples), dtype=np.float64)
    if total_samples == 0:
        return out
    for idx, layer in enumerate(layers):
        if not layer.enabled or layer.intensity <= 0.0:
            continue
        gain = float(np.clip(layer.intensity, 0.0, 1.5))
        out += _synth_layer(layer.name, total_samples, seed=seed + idx * 31) * gain
    return fades(out, min(fade_s, total_samples / SR * 0.25), min(fade_s, total_samples / SR * 0.25))
