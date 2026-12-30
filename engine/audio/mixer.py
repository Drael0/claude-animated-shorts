"""Stem-based audio mixer orchestrating narrator, Foley, ambience, and music.

Outputs:
- ``stem_narrator.wav``, ``stem_foley.wav``, ``stem_ambience.wav``, ``stem_music.wav``
- ``mix.wav`` (48 kHz, stereo, 24-bit, target -15.0 LUFS, true-peak <= -1.0 dBTP)
- ``audio_report.json`` (loudness, ffmpeg ebur128 cross-check, cues, unverified_checks)
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from engine.audio.adapter import (
    SR,
    dbg,
    detect_speech_spans_from_audio,
    duck_db,
    ffmpeg_ebur128,
    limiter,
    lra,
    lufs,
    speech_spans,
    true_peak,
    write_wav,
)
from engine.audio.ambience import AmbienceLayerConfig, render_ambience, suggest_layers_for_context
from engine.audio.foley import FoleyBuildResult, build_foley_from_scene_plan
from engine.audio.narrator import NarratorFXSegment, load_narrator_track
from engine.audio.score import EmotionName, MusicCue, render_score
from engine.director.planner import DirectorPlan
from engine.schema.types import EpisodeBrief, LocationSheet, ProjectSettings, StyleProfile

TARGET_LUFS = -15.0
LIMITER_CEIL_DBTP = -1.2


@dataclass
class MixOptions:
    """Optional overrides for mixing a single episode."""

    duration_s: float | None = None
    voice_start_offset_s: float = 0.0
    target_lufs: float = TARGET_LUFS
    ceiling_dbtp: float = LIMITER_CEIL_DBTP
    duck_music_db: float = -6.0
    duck_ambience_db: float = -3.0
    foley_gain_db: float = -2.0
    ambience_gain_db: float = -12.0
    music_gain_db: float = -10.5
    seed: int = 2026
    ambience_layers: list[AmbienceLayerConfig] | None = None
    music_cues: list[MusicCue] | None = None
    narrator_fx: list[NarratorFXSegment] = field(default_factory=list)
    run_ffmpeg_check: bool = True


@dataclass
class MixReport:
    """Serializable summary of a rendered audio mix."""

    mix_path: str
    stems: dict[str, str]
    duration_s: float
    integrated_lufs: float
    lra_lu: float
    true_peak_dbtp: float
    ffmpeg_ebur128: dict[str, Any]
    foley_cue_count: int
    foley_suppressed_duplicates: int
    foley_unmatched_events: list[str]
    music_cue_count: int
    ambience_layers_enabled: list[str]
    creative_notes_applied: list[str]
    unverified_checks: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "mix_path": self.mix_path,
            "stems": self.stems,
            "duration_s": round(self.duration_s, 3),
            "integrated_lufs": round(self.integrated_lufs, 2),
            "lra_lu": round(self.lra_lu, 2),
            "true_peak_dbtp": round(self.true_peak_dbtp, 2),
            "ffmpeg_ebur128": self.ffmpeg_ebur128,
            "foley_cue_count": self.foley_cue_count,
            "foley_suppressed_duplicates": self.foley_suppressed_duplicates,
            "foley_unmatched_events": self.foley_unmatched_events,
            "music_cue_count": self.music_cue_count,
            "ambience_layers_enabled": self.ambience_layers_enabled,
            "creative_notes_applied": self.creative_notes_applied,
            "unverified_checks": self.unverified_checks,
        }


def _emotion_from_mood(mood: str) -> EmotionName:
    m = mood.strip().lower()
    if any(k in m for k in ("thrill", "tension", "gerilim", "horror", "suspense", "dark")):
        return "tension"
    if any(k in m for k in ("mystery", "gizem", "noir")):
        return "mystery"
    if any(k in m for k in ("sad", "hüzün", "drama", "dram", "melanchol")):
        return "sadness"
    if any(k in m for k in ("action", "aksiyon", "energy", "energetic")):
        return "action"
    if any(k in m for k in ("relief", "warm", "comedy", "komedi", "calm")):
        return "relief"
    return "mystery"


def _parse_creative_audio_notes(brief: EpisodeBrief) -> dict[str, Any]:
    raw = ""
    if brief.creative_brief and brief.creative_brief.lighting_and_audio_notes:
        raw = brief.creative_brief.lighting_and_audio_notes
    low = raw.lower()
    return {
        "raw": raw,
        "force_no_music": any(k in low for k in ("no music", "müzik yok", "sessiz")),
        "enable_rain": any(k in low for k in ("rain", "yağmur")),
        "enable_wind": any(k in low for k in ("wind", "rüzgar", "rüzgâr")),
        "dropout_tension": any(k in low for k in ("dropout", "ani sessizlik", "dead stop")),
    }


def _derive_music_cues(
    plan: DirectorPlan,
    style: StyleProfile,
    notes: dict[str, Any],
) -> list[MusicCue]:
    if notes["force_no_music"]:
        return []
    default_emotion = _emotion_from_mood(style.audio_mood)
    cues: list[MusicCue] = []
    for shot in plan.scene_plan.shots:
        cam = plan.camera_specs.get(shot.shot_id)
        # Honor intentional silence / atmosphere holds with no forced music
        is_silent_hold = shot.beat_kind in ("atmosphere", "silent_action") and cam is not None and cam.motion == "static"
        if is_silent_hold and notes["dropout_tension"]:
            cues.append(MusicCue(shot.start_s, shot.end_s, emotion="none", intensity=0.0, dropout=True))
            continue
        emotion: EmotionName = default_emotion
        intensity = 0.52
        if shot.beat_kind == "reaction":
            intensity = 0.65
        elif shot.beat_kind == "symbolic":
            emotion = "mystery" if default_emotion != "tension" else "tension"
            intensity = 0.58
        elif shot.beat_kind == "atmosphere":
            intensity = 0.36
        sting = bool(cam is not None and cam.shake is not None)
        cues.append(
            MusicCue(
                start_s=shot.start_s,
                end_s=shot.end_s,
                emotion=emotion,
                intensity=intensity,
                dropout=False,
                sting_at_end=sting,
            )
        )
    return cues


def _load_speech_spans(brief: EpisodeBrief, mono_narrator: np.ndarray) -> list[tuple[float, float]]:
    if brief.words_timing_path and os.path.exists(brief.words_timing_path):
        with open(brief.words_timing_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list) and data and isinstance(data[0], dict) and "s" in data[0]:
            return speech_spans(data)
    return detect_speech_spans_from_audio(mono_narrator, sr=SR)


def _norm_stem_relative(stem: np.ndarray, ref_lufs: float, rel_db: float) -> np.ndarray:
    cur = lufs(stem)
    if cur <= -70.0 or ref_lufs <= -70.0:
        return stem
    return stem * dbg((ref_lufs + rel_db) - cur)


def mix_episode(
    *,
    plan: DirectorPlan,
    brief: EpisodeBrief,
    project: ProjectSettings,
    style: StyleProfile,
    locations: dict[str, LocationSheet] | None = None,
    output_dir: str | os.PathLike[str],
    options: MixOptions | None = None,
) -> MixReport:
    """Build and render the 4 stems + final mastered mix for an episode."""
    opts = options or MixOptions()
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    plan_dur = max((s.end_s for s in plan.scene_plan.shots), default=0.0)
    duration_s = opts.duration_s if opts.duration_s is not None else max(plan_dur, 1.0)
    total_n = max(1, int(round(duration_s * SR)))

    # 1. Single narrator (enforces policy; never synthesizes extra TTS)
    stem_narrator, mono_narrator = load_narrator_track(
        brief,
        project,
        duration_s=duration_s,
        start_offset_s=opts.voice_start_offset_s,
        fx_segments=opts.narrator_fx,
    )
    narr_lufs = lufs(stem_narrator)

    # 2. Event-driven Foley strictly from ScenePlan
    foley_res: FoleyBuildResult = build_foley_from_scene_plan(
        plan.scene_plan,
        total_samples=total_n,
        seed=opts.seed + 13,
    )
    stem_foley = foley_res.stem * dbg(opts.foley_gain_db)

    # 3. Ambience layers driven by location + style + creative audio notes
    notes = _parse_creative_audio_notes(brief)
    applied_notes: list[str] = []
    if opts.ambience_layers is not None:
        amb_layers = list(opts.ambience_layers)
    else:
        first_loc = plan.scene_plan.shots[0].location_id if plan.scene_plan.shots else "indoor"
        loc_hint = first_loc
        if locations and first_loc in locations:
            loc_hint = f"{first_loc} {locations[first_loc].name}"
        amb_layers = suggest_layers_for_context(loc_hint, style.audio_mood)
        if notes["enable_rain"]:
            found = False
            for lyr in amb_layers:
                if lyr.name == "rain":
                    lyr.enabled = True
                    found = True
            if not found:
                amb_layers.append(AmbienceLayerConfig("rain", enabled=True, intensity=0.45))
            applied_notes.append("enabled_rain_from_creative_notes")
        if notes["enable_wind"]:
            found = False
            for lyr in amb_layers:
                if lyr.name == "wind":
                    lyr.enabled = True
                    found = True
            if not found:
                amb_layers.append(AmbienceLayerConfig("wind", enabled=True, intensity=0.40))
            applied_notes.append("enabled_wind_from_creative_notes")

    stem_ambience = render_ambience(amb_layers, total_n, seed=opts.seed + 37)
    stem_ambience = _norm_stem_relative(stem_ambience, narr_lufs, opts.ambience_gain_db)

    # 4. Emotion-driven music score (optional, seeded)
    if opts.music_cues is not None:
        music_cues = list(opts.music_cues)
    else:
        music_cues = _derive_music_cues(plan, style, notes)
        if notes["force_no_music"]:
            applied_notes.append("disabled_music_from_creative_notes")
        if notes["dropout_tension"]:
            applied_notes.append("enabled_tension_dropout_from_creative_notes")

    stem_music = render_score(music_cues, total_n, seed=opts.seed + 71)
    stem_music = _norm_stem_relative(stem_music, narr_lufs, opts.music_gain_db)

    # 5. Speech-aware ducking on music and ambience
    spans = _load_speech_spans(brief, mono_narrator)
    music_duck = dbg(duck_db(spans, total_n, depth_db=opts.duck_music_db))
    amb_duck = dbg(duck_db(spans, total_n, depth_db=opts.duck_ambience_db))
    stem_music_ducked = stem_music * music_duck[None, :]
    stem_ambience_ducked = stem_ambience * amb_duck[None, :]

    # 6. Master sum -> loudness normalize -> 4x-oversampled look-ahead limiter
    raw_mix = stem_narrator + stem_foley + stem_ambience_ducked + stem_music_ducked
    cur_lufs = lufs(raw_mix)
    master_gain = dbg(opts.target_lufs - cur_lufs) if cur_lufs > -70.0 else 1.0

    g_narr = stem_narrator * master_gain
    g_foley = stem_foley * master_gain
    g_amb = stem_ambience_ducked * master_gain
    g_music = stem_music_ducked * master_gain
    mix_pre_lim = raw_mix * master_gain
    mix_final, _gr = limiter(mix_pre_lim, ceil_db=opts.ceiling_dbtp)

    # Write 4 stems + final mix (24-bit / 48 kHz stereo)
    stem_paths = {
        "narrator": str(out_dir / "stem_narrator.wav"),
        "foley": str(out_dir / "stem_foley.wav"),
        "ambience": str(out_dir / "stem_ambience.wav"),
        "music": str(out_dir / "stem_music.wav"),
    }
    write_wav(stem_paths["narrator"], g_narr, bits=24)
    write_wav(stem_paths["foley"], g_foley, bits=24)
    write_wav(stem_paths["ambience"], g_amb, bits=24)
    write_wav(stem_paths["music"], g_music, bits=24)

    mix_path = str(out_dir / "mix.wav")
    write_wav(mix_path, mix_final, bits=24)

    ebur = ffmpeg_ebur128(mix_path) if opts.run_ffmpeg_check else {"raw": "skipped"}
    unverified = [
        "Perceptual timbre realism of synthesized Foley requires human listening.",
        "Emotional fit between procedural music score and narrative subtext requires human review.",
    ]
    if foley_res.unmatched_events:
        unverified.append(f"Unmatched visual events had no registered Foley generator: {foley_res.unmatched_events}")

    report = MixReport(
        mix_path=mix_path,
        stems=stem_paths,
        duration_s=total_n / SR,
        integrated_lufs=lufs(mix_final),
        lra_lu=lra(mix_final),
        true_peak_dbtp=float(true_peak(mix_final)),
        ffmpeg_ebur128=ebur,
        foley_cue_count=len(foley_res.cues),
        foley_suppressed_duplicates=foley_res.suppressed_duplicates,
        foley_unmatched_events=foley_res.unmatched_events,
        music_cue_count=len(music_cues),
        ambience_layers_enabled=[l.name for l in amb_layers if l.enabled and l.intensity > 0],
        creative_notes_applied=applied_notes,
        unverified_checks=unverified,
    )
    (out_dir / "audio_report.json").write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return report
