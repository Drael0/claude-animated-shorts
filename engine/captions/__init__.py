"""Story-independent caption engine (Phase 6)."""

from engine.captions.core import (
    CaptionAnim,
    CaptionCue,
    CaptionStyle,
    CaptionTrack,
    WordToken,
    build_caption_track,
    caption_style_for_profile,
    fallback_words_from_spans,
    load_words_json,
    to_srt,
    to_vtt,
    validate_safe_area,
)

__all__ = [
    "CaptionAnim",
    "CaptionCue",
    "CaptionStyle",
    "CaptionTrack",
    "WordToken",
    "build_caption_track",
    "caption_style_for_profile",
    "fallback_words_from_spans",
    "load_words_json",
    "to_srt",
    "to_vtt",
    "validate_safe_area",
]
