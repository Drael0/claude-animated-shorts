"""Story-independent audio design and synchronization engine (Phase 4)."""

from engine.audio.adapter import SR, ffmpeg_ebur128, limiter, lufs, true_peak
from engine.audio.ambience import AmbienceLayerConfig, render_ambience, suggest_layers_for_context
from engine.audio.foley import (
    FoleyBuildResult,
    FoleyCue,
    build_foley_from_scene_plan,
    list_foley_types,
    register_foley,
)
from engine.audio.mixer import LIMITER_CEIL_DBTP, TARGET_LUFS, MixOptions, MixReport, mix_episode
from engine.audio.narrator import (
    NarratorFXPreset,
    NarratorFXSegment,
    SingleNarratorViolationError,
    load_narrator_track,
    validate_single_narrator,
)
from engine.audio.score import EmotionName, MusicCue, render_score, render_sting
from engine.audio.spatial import AcousticSpace, SpatialParams, apply_spatial, compute_spatial_params

__all__ = [
    "SR",
    "TARGET_LUFS",
    "LIMITER_CEIL_DBTP",
    "AcousticSpace",
    "AmbienceLayerConfig",
    "EmotionName",
    "FoleyBuildResult",
    "FoleyCue",
    "MixOptions",
    "MixReport",
    "MusicCue",
    "NarratorFXPreset",
    "NarratorFXSegment",
    "SingleNarratorViolationError",
    "SpatialParams",
    "apply_spatial",
    "build_foley_from_scene_plan",
    "compute_spatial_params",
    "ffmpeg_ebur128",
    "limiter",
    "list_foley_types",
    "load_narrator_track",
    "lufs",
    "mix_episode",
    "register_foley",
    "render_ambience",
    "render_score",
    "render_sting",
    "suggest_layers_for_context",
    "true_peak",
    "validate_single_narrator",
]
