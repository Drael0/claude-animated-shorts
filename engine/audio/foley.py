"""Extensible event-driven Foley synthesis driven strictly by ``ScenePlan``.

No random sounds are invented for events that do not occur visually.
Duplicate events within a short cooldown window are suppressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

from engine.audio.adapter import (
    SR,
    TAU,
    bp,
    colored,
    fades,
    hp,
    lp,
    modal,
    ns,
    place,
    rng,
    tt,
)
from engine.audio.spatial import AcousticSpace, SpatialParams, apply_spatial, compute_spatial_params
from engine.schema.types import SceneEvent, ScenePlan

FoleyGenerator = Callable[[float, np.random.Generator, dict[str, Any]], np.ndarray]

_FOLEY_REGISTRY: dict[str, FoleyGenerator] = {}
_DEFAULT_COOLDOWN_S: dict[str, float] = {
    "footstep": 0.16,
    "button_press": 0.12,
    "phone_tap": 0.10,
    "door_open": 0.40,
    "door_creak": 0.45,
    "door_slam": 0.30,
    "phone_buzz": 0.35,
    "cloth_rustle": 0.25,
    "impact": 0.18,
    "elevator_hum": 0.80,
}


def register_foley(event_type: str, generator: FoleyGenerator, cooldown_s: float = 0.18) -> None:
    """Register (or override) a Foley sound generator for ``event_type``."""
    key = event_type.strip().lower()
    if not key:
        raise ValueError("event_type must be non-empty")
    _FOLEY_REGISTRY[key] = generator
    _DEFAULT_COOLDOWN_S[key] = max(0.0, float(cooldown_s))


def list_foley_types() -> list[str]:
    """Return sorted registered Foley event types."""
    return sorted(_FOLEY_REGISTRY.keys())


# ---------------------------------------------------------------- built-in Foley generators
def _gen_footstep(intensity: float, r: np.random.Generator, meta: dict[str, Any]) -> np.ndarray:
    dur = 0.14
    t = tt(dur)
    pitch = float(meta.get("pitch_scale", r.uniform(0.90, 1.12)))
    thump = np.sin(TAU * (82.0 * pitch) * t * (1.0 - 0.35 * t)) * np.exp(-t / 0.022)
    scuff = bp(r.standard_normal(len(t)), 700.0 * pitch, 2800.0 * pitch, order=2) * np.exp(-t / 0.035) * 0.45
    return fades((thump * 0.85 + scuff) * intensity * 0.55, 0.001, 0.02)


def _gen_door_open(intensity: float, r: np.random.Generator, meta: dict[str, Any]) -> np.ndarray:
    dur = 0.55
    t = tt(dur)
    latch = bp(r.standard_normal(len(t)), 900.0, 3600.0, order=2) * np.exp(-t / 0.018) * 0.7
    body = modal(dur, [(135.0, 0.45, 0.14), (285.0, 0.25, 0.09)], r) * np.exp(-t / 0.22)
    air = lp(colored(len(t), r, slope=1.2), 650.0, order=2) * np.sin(np.pi * np.clip(t / dur, 0, 1)) * 0.18
    return fades((latch + body * 0.6 + air) * intensity * 0.50, 0.002, 0.05)


def _gen_door_creak(intensity: float, r: np.random.Generator, meta: dict[str, Any]) -> np.ndarray:
    dur = 0.65
    t = tt(dur)
    f0 = float(meta.get("freq_hz", r.uniform(240.0, 340.0)))
    sweep = f0 * (1.0 + 0.18 * np.sin(TAU * 2.1 * t) + 0.12 * t)
    ph = np.cumsum(TAU * sweep / SR)
    # Stick-slip squeak harmonics
    y = np.sin(ph) * 0.55 + np.sin(2.0 * ph) * 0.30 + np.sin(3.0 * ph) * 0.15
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.8
    env *= 0.65 + 0.35 * np.sin(TAU * 13.0 * t + r.uniform(0, TAU))
    return fades(bp(y * env, 220.0, 2400.0, order=2) * intensity * 0.28, 0.01, 0.06)


def _gen_door_slam(intensity: float, r: np.random.Generator, meta: dict[str, Any]) -> np.ndarray:
    dur = 0.45
    t = tt(dur)
    boom = np.sin(TAU * 68.0 * t * np.exp(-t / 0.09)) * np.exp(-t / 0.075)
    crack = bp(r.standard_normal(len(t)), 400.0, 3200.0, order=2) * np.exp(-t / 0.016) * 0.9
    rattle = modal(dur, [(190.0, 0.35, 0.12), (420.0, 0.20, 0.08)], r)
    return fades((boom * 0.9 + crack * 0.65 + rattle * 0.4) * intensity * 0.72, 0.0005, 0.05)


def _gen_phone_buzz(intensity: float, r: np.random.Generator, meta: dict[str, Any]) -> np.ndarray:
    dur = 0.55
    t = tt(dur)
    gate = ((t < 0.22) | ((t >= 0.30) & (t < 0.52))).astype(np.float64)
    carrier = np.sin(TAU * 145.0 * t) * 0.6 + np.sin(TAU * 290.0 * t) * 0.35 + np.sin(TAU * 435.0 * t) * 0.15
    buzz = lp(carrier + r.standard_normal(len(t)) * 0.08, 900.0, order=2) * gate
    return fades(buzz * intensity * 0.38, 0.004, 0.03)


def _gen_phone_tap(intensity: float, r: np.random.Generator, meta: dict[str, Any]) -> np.ndarray:
    dur = 0.05
    t = tt(dur)
    tick = hp(r.standard_normal(len(t)), 2200.0, order=2) * np.exp(-t / 0.003)
    glass = np.sin(TAU * 1850.0 * t) * np.exp(-t / 0.006) * 0.35
    return fades((tick + glass) * intensity * 0.34, 0.0003, 0.01)


def _gen_button_press(intensity: float, r: np.random.Generator, meta: dict[str, Any]) -> np.ndarray:
    dur = 0.09
    t = tt(dur)
    click = bp(r.standard_normal(len(t)), 1400.0, 5200.0, order=2) * np.exp(-t / 0.004)
    body = np.sin(TAU * 360.0 * t) * np.exp(-t / 0.014) * 0.4
    chime = np.sin(TAU * 980.0 * t) * np.exp(-t / 0.045) * 0.18 if meta.get("elevator_chime") else 0.0
    return fades((click * 0.75 + body + chime) * intensity * 0.45, 0.0004, 0.015)


def _gen_cloth_rustle(intensity: float, r: np.random.Generator, meta: dict[str, Any]) -> np.ndarray:
    dur = 0.32
    t = tt(dur)
    nz = bp(colored(len(t), r, slope=0.5), 1100.0, 5500.0, order=2)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.4
    return fades(nz * env * intensity * 0.22, 0.01, 0.05)


def _gen_impact(intensity: float, r: np.random.Generator, meta: dict[str, Any]) -> np.ndarray:
    dur = 0.38
    t = tt(dur)
    sub = np.sin(TAU * 58.0 * t * np.exp(-t / 0.12)) * np.exp(-t / 0.08)
    hit = bp(r.standard_normal(len(t)), 250.0, 2600.0, order=2) * np.exp(-t / 0.020) * 0.85
    return fades((sub * 0.9 + hit * 0.6) * intensity * 0.78, 0.0005, 0.04)


def _gen_elevator_hum(intensity: float, r: np.random.Generator, meta: dict[str, Any]) -> np.ndarray:
    dur = float(meta.get("duration_s", 1.8))
    t = tt(dur)
    hum = np.sin(TAU * 60.0 * t) * 0.45 + np.sin(TAU * 120.0 * t) * 0.28 + np.sin(TAU * 180.0 * t) * 0.10
    motor = bp(colored(len(t), r, slope=1.5), 90.0, 420.0, order=2) * 0.30
    return fades((hum + motor) * intensity * 0.26, 0.12, 0.18)


for _name, _fn in [
    ("footstep", _gen_footstep),
    ("door_open", _gen_door_open),
    ("door_creak", _gen_door_creak),
    ("door_slam", _gen_door_slam),
    ("phone_buzz", _gen_phone_buzz),
    ("phone_tap", _gen_phone_tap),
    ("button_press", _gen_button_press),
    ("cloth_rustle", _gen_cloth_rustle),
    ("impact", _gen_impact),
    ("elevator_hum", _gen_elevator_hum),
]:
    register_foley(_name, _fn, _DEFAULT_COOLDOWN_S[_name])


# ---------------------------------------------------------------- cue planning & rendering
@dataclass
class FoleyCue:
    """Resolved Foley placement tied to a concrete ``SceneEvent``."""

    time_s: float
    event_type: str
    shot_id: str
    intensity: float
    spatial: SpatialParams
    object_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class FoleyBuildResult:
    """Rendered Foley stem plus diagnostics for auditing."""

    stem: np.ndarray
    cues: list[FoleyCue]
    suppressed_duplicates: int
    unmatched_events: list[str]


def _normalize_event_type(raw_type: str) -> str:
    low = raw_type.strip().lower()
    if low in _FOLEY_REGISTRY:
        return low
    aliases = {
        "walk": "footstep",
        "step": "footstep",
        "run_step": "footstep",
        "door": "door_open",
        "open_door": "door_open",
        "close_door": "door_slam",
        "slam": "door_slam",
        "creak": "door_creak",
        "button": "button_press",
        "press_button": "button_press",
        "phone": "phone_buzz",
        "notification": "phone_buzz",
        "tap": "phone_tap",
        "cloth": "cloth_rustle",
        "rustle": "cloth_rustle",
        "hit": "impact",
        "thud": "impact",
        "elevator": "elevator_hum",
    }
    return aliases.get(low, low)


def build_foley_from_scene_plan(
    scene_plan: ScenePlan,
    *,
    total_samples: int,
    seed: int = 42,
    default_acoustic_space: AcousticSpace = "room_reverb",
) -> FoleyBuildResult:
    """Extract and synthesize Foley strictly from ``scene_plan`` events.

    - Deduplicates identical ``(event_type, object_id)`` hits inside cooldown.
    - Tracks unknown event types in ``unmatched_events`` instead of inventing sounds.
    """
    r = rng(seed)
    buf = np.zeros((2, total_samples), dtype=np.float64)
    cues: list[FoleyCue] = []
    unmatched: list[str] = []
    suppressed = 0
    last_time_by_key: dict[tuple[str, str | None], float] = {}

    for shot in scene_plan.shots:
        for idx, ev in enumerate(shot.events):
            etype = _normalize_event_type(ev.event_type)
            if etype not in _FOLEY_REGISTRY:
                unmatched.append(f"{shot.shot_id}:{ev.event_type}")
                continue
            # SceneEvent.time_s may be absolute episode time (inside shot window) or shot-relative offset
            if float(shot.start_s) <= float(ev.time_s) <= float(shot.end_s) + 0.01:
                ev_t = float(ev.time_s)
            else:
                ev_t = float(shot.start_s) + float(ev.time_s)
            if ev_t < 0.0 or ev_t >= total_samples / SR:
                continue
            obj_id = ev.target_id or ev.actor_id
            dedup_key = (etype, obj_id)
            cooldown = _DEFAULT_COOLDOWN_S.get(etype, 0.18)
            prev_t = last_time_by_key.get(dedup_key)
            if prev_t is not None and (ev_t - prev_t) < cooldown:
                suppressed += 1
                continue
            last_time_by_key[dedup_key] = ev_t

            meta = dict(ev.detail or {})
            intensity = float(np.clip(meta.get("intensity", 0.8), 0.1, 1.5))
            space = meta.get("acoustic_space", default_acoustic_space)
            if space not in ("open_space", "room_reverb", "behind_door", "behind_wall"):
                space = default_acoustic_space
            sp = compute_spatial_params(
                source_x=float(meta.get("source_x", 0.0)),
                camera_x=float(meta.get("camera_x", 0.0)),
                distance_m=float(meta.get("distance_m", 1.8)),
                acoustic_space=space,
            )
            mono = _FOLEY_REGISTRY[etype](intensity, r, meta)
            stereo = apply_spatial(mono, sp)
            place(buf, stereo, ev_t, gain=1.0)
            cues.append(
                FoleyCue(
                    time_s=round(ev_t, 4),
                    event_type=etype,
                    shot_id=shot.shot_id,
                    intensity=round(intensity, 3),
                    spatial=sp,
                    object_id=obj_id,
                    metadata=meta,
                )
            )

    return FoleyBuildResult(
        stem=buf,
        cues=cues,
        suppressed_duplicates=suppressed,
        unmatched_events=unmatched,
    )
