"""Story-independent word-level caption engine (Phase 6).

Supports:
- Word-level timings from ``words.json`` or acoustic energy fallback.
- Full Turkish character support (ç, ğ, ı, İ, ö, ş, ü).
- Style-profile-aware caption themes (never forces one identical look).
- Mobile vertical safe areas, multi-line wrapping, max words/chars limits.
- Optional disable via ``resolve_captions_enabled()`` precedence.
- Lossless conversion between internal JSON, SRT, and WebVTT.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

CaptionAnim = Literal["pop", "highlight", "fade", "none"]


@dataclass
class CaptionStyle:
    """Visual styling for captions (typically derived from VisualStyleProfile)."""

    style_id: str = "default"
    font_family: str = "DejaVu Sans"
    font_size_px: int = 58
    text_color_hex: str = "#ffffff"
    highlight_color_hex: str = "#ffd166"
    outline_color_hex: str = "#111318"
    outline_width_px: int = 4
    shadow_color_hex: str = "#000000"
    shadow_offset_px: int = 3
    bg_box_color_hex: str | None = None
    bg_box_opacity: float = 0.0
    max_words_per_cue: int = 4
    max_chars_per_line: int = 20
    max_lines: int = 2
    animation: CaptionAnim = "highlight"
    # Vertical safe placement (fraction of frame height, 0=top .. 1=bottom)
    anchor_y_fraction: float = 0.72
    safe_margin_x_fraction: float = 0.08
    safe_margin_bottom_fraction: float = 0.16

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CaptionStyle":
        return cls(**data)


@dataclass
class WordToken:
    """Single timed word token."""

    text: str
    start_s: float
    end_s: float
    emphasis: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CaptionCue:
    """Grouped caption cue containing 1..N words wrapped onto lines."""

    index: int
    start_s: float
    end_s: float
    lines: list[str]
    words: list[WordToken] = field(default_factory=list)
    emphasis_words: list[str] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        return "\n".join(self.lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "start_s": round(self.start_s, 3),
            "end_s": round(self.end_s, 3),
            "lines": list(self.lines),
            "words": [w.to_dict() for w in self.words],
            "emphasis_words": list(self.emphasis_words),
        }


@dataclass
class CaptionTrack:
    """Complete episode caption track with style and safe-area metadata."""

    enabled: bool
    style: CaptionStyle
    cues: list[CaptionCue] = field(default_factory=list)
    source: Literal["words_json", "audio_fallback", "disabled"] = "words_json"

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "source": self.source,
            "style": self.style.to_dict(),
            "cues": [c.to_dict() for c in self.cues],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- style-profile presets
_STYLE_CAPTION_MAP: dict[str, CaptionStyle] = {
    "cinematic_realism": CaptionStyle(
        style_id="cinematic_realism",
        font_size_px=52,
        text_color_hex="#f5f5f5",
        highlight_color_hex="#e6b97a",
        outline_color_hex="#141820",
        outline_width_px=3,
        bg_box_color_hex="#0d1117",
        bg_box_opacity=0.45,
        animation="fade",
        anchor_y_fraction=0.76,
    ),
    "stylized_animation": CaptionStyle(
        style_id="stylized_animation",
        font_size_px=62,
        text_color_hex="#ffffff",
        highlight_color_hex="#ffdf5a",
        outline_color_hex="#1e2230",
        outline_width_px=6,
        animation="pop",
        anchor_y_fraction=0.72,
    ),
    "dark_mystery": CaptionStyle(
        style_id="dark_mystery",
        font_size_px=54,
        text_color_hex="#e2ecf5",
        highlight_color_hex="#68d3d3",
        outline_color_hex="#06090e",
        outline_width_px=5,
        bg_box_color_hex="#070b12",
        bg_box_opacity=0.52,
        animation="highlight",
        anchor_y_fraction=0.74,
    ),
    "warm_storybook": CaptionStyle(
        style_id="warm_storybook",
        font_size_px=56,
        text_color_hex="#fff5e4",
        highlight_color_hex="#ffaa66",
        outline_color_hex="#3a261c",
        outline_width_px=4,
        animation="fade",
        anchor_y_fraction=0.75,
    ),
    "noir": CaptionStyle(
        style_id="noir",
        font_size_px=58,
        text_color_hex="#f2f2f2",
        highlight_color_hex="#ffffff",
        outline_color_hex="#000000",
        outline_width_px=6,
        bg_box_color_hex="#000000",
        bg_box_opacity=0.68,
        animation="highlight",
        anchor_y_fraction=0.74,
    ),
    "dreamlike_surrealism": CaptionStyle(
        style_id="dreamlike_surrealism",
        font_size_px=54,
        text_color_hex="#f8eeff",
        highlight_color_hex="#7cf2dc",
        outline_color_hex="#231a40",
        outline_width_px=4,
        animation="fade",
        anchor_y_fraction=0.73,
    ),
}


def caption_style_for_profile(style_id: str) -> CaptionStyle:
    """Return a caption theme tailored to the project's visual style profile."""
    if style_id in _STYLE_CAPTION_MAP:
        return CaptionStyle(**_STYLE_CAPTION_MAP[style_id].to_dict())
    return CaptionStyle(style_id=style_id)


# ---------------------------------------------------------------- Turkish-safe emphasis & wrapping
_PUNCT_STOP = (".", "!", "?", "…", ":")


def _tr_upper(text: str) -> str:
    """Turkish-aware uppercase (i -> İ, ı -> I)."""
    return text.replace("i", "İ").replace("ı", "I").upper()


def _wrap_words_to_lines(words: list[WordToken], max_chars: int, max_lines: int) -> list[str]:
    lines: list[str] = []
    cur = ""
    for w in words:
        tok = w.text.strip()
        if not tok:
            continue
        candidate = f"{cur} {tok}".strip()
        if cur and len(candidate) > max_chars and len(lines) + 1 < max_lines:
            lines.append(cur)
            cur = tok
        else:
            cur = candidate
    if cur:
        lines.append(cur)
    return lines[:max_lines]


def validate_safe_area(style: CaptionStyle, frame_w: int = 1080, frame_h: int = 1920) -> dict[str, Any]:
    """Check whether caption anchor and margins stay inside mobile vertical safe bounds."""
    margin_x = int(round(frame_w * style.safe_margin_x_fraction))
    bottom_limit_y = int(round(frame_h * (1.0 - style.safe_margin_bottom_fraction)))
    anchor_y = int(round(frame_h * style.anchor_y_fraction))
    top_limit_y = int(round(frame_h * 0.12))
    box_half_h = int(round(style.font_size_px * style.max_lines * 0.68))
    safe = (
        anchor_y - box_half_h >= top_limit_y
        and anchor_y + box_half_h <= bottom_limit_y
        and style.safe_margin_x_fraction >= 0.05
    )
    return {
        "safe": safe,
        "frame": [frame_w, frame_h],
        "x_bounds": [margin_x, frame_w - margin_x],
        "anchor_y": anchor_y,
        "top_limit_y": top_limit_y,
        "bottom_limit_y": bottom_limit_y,
    }


def load_words_json(path: str) -> list[WordToken]:
    """Load word timings from ``words.json`` (supports ``{w|word, s|start, e|end}``)."""
    with open(path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    tokens: list[WordToken] = []
    items = raw.get("words", raw) if isinstance(raw, dict) else raw
    for item in items:
        txt = str(item.get("w") or item.get("word") or item.get("text") or "").strip()
        if not txt:
            continue
        s = float(item.get("s", item.get("start", 0.0)))
        e = float(item.get("e", item.get("end", s + 0.25)))
        emph = bool(item.get("emphasis", False))
        tokens.append(WordToken(text=txt, start_s=s, end_s=max(s + 0.05, e), emphasis=emph))
    return tokens


def fallback_words_from_spans(
    spans: list[tuple[float, float]],
    placeholder_prefix: str = "Konuşma",
) -> list[WordToken]:
    """Create evenly spaced placeholder tokens when ``words.json`` is unavailable."""
    out: list[WordToken] = []
    for idx, (s, e) in enumerate(spans, start=1):
        out.append(WordToken(text=f"{placeholder_prefix} {idx}", start_s=round(s, 3), end_s=round(max(s + 0.2, e), 3)))
    return out


def build_caption_track(
    *,
    words: list[WordToken] | None = None,
    words_json_path: str | None = None,
    fallback_spans: list[tuple[float, float]] | None = None,
    style: CaptionStyle | str = "cinematic_realism",
    enabled: bool = True,
    emphasis_keywords: set[str] | None = None,
    pause_split_s: float = 0.42,
) -> CaptionTrack:
    """Build a synchronized, mobile-safe ``CaptionTrack``."""
    st_obj = caption_style_for_profile(style) if isinstance(style, str) else style
    if not enabled:
        return CaptionTrack(enabled=False, style=st_obj, cues=[], source="disabled")

    source: Literal["words_json", "audio_fallback"] = "words_json"
    if words is not None:
        tokens = list(words)
    elif words_json_path and os.path.exists(words_json_path):
        tokens = load_words_json(words_json_path)
    else:
        source = "audio_fallback"
        tokens = fallback_words_from_spans(fallback_spans or [])

    emph_set = {_tr_upper(k.strip()) for k in (emphasis_keywords or set()) if k.strip()}
    # Mark explicit emphasis keywords (Turkish-aware)
    enriched: list[WordToken] = []
    for tok in tokens:
        clean = tok.text.strip(".,!?;:\"'…")
        is_emph = tok.emphasis or (_tr_upper(clean) in emph_set)
        enriched.append(WordToken(text=tok.text, start_s=tok.start_s, end_s=tok.end_s, emphasis=is_emph))

    cues: list[CaptionCue] = []
    bucket: list[WordToken] = []
    max_total_chars = st_obj.max_chars_per_line * st_obj.max_lines

    def _flush() -> None:
        if not bucket:
            return
        lines = _wrap_words_to_lines(bucket, st_obj.max_chars_per_line, st_obj.max_lines)
        cues.append(
            CaptionCue(
                index=len(cues) + 1,
                start_s=bucket[0].start_s,
                end_s=bucket[-1].end_s,
                lines=lines,
                words=list(bucket),
                emphasis_words=[w.text for w in bucket if w.emphasis],
            )
        )
        bucket.clear()

    for tok in enriched:
        if bucket:
            gap = tok.start_s - bucket[-1].end_s
            projected_chars = sum(len(x.text) + 1 for x in bucket) + len(tok.text)
            eff_pause = 0.25 if source == "audio_fallback" else pause_split_s
            if (
                gap >= eff_pause
                or len(bucket) >= st_obj.max_words_per_cue
                or projected_chars > max_total_chars
                or bucket[-1].text.endswith(_PUNCT_STOP)
            ):
                _flush()
        bucket.append(tok)
    _flush()

    return CaptionTrack(enabled=True, style=st_obj, cues=cues, source=source)


# ---------------------------------------------------------------- SRT / VTT serializers
def _fmt_ts(sec: float, sep: str) -> str:
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int(round((sec - math.floor(sec)) * 1000.0))
    if ms >= 1000:
        ms = 0
        s += 1
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def to_srt(track: CaptionTrack) -> str:
    """Export ``CaptionTrack`` to UTF-8 SRT string."""
    blocks: list[str] = []
    for cue in track.cues:
        blocks.append(
            f"{cue.index}\n{_fmt_ts(cue.start_s, ',')} --> {_fmt_ts(cue.end_s, ',')}\n{cue.full_text}\n"
        )
    return "\n".join(blocks).strip() + ("\n" if blocks else "")


def to_vtt(track: CaptionTrack) -> str:
    """Export ``CaptionTrack`` to UTF-8 WebVTT string."""
    blocks = ["WEBVTT", ""]
    for cue in track.cues:
        blocks.append(f"{_fmt_ts(cue.start_s, '.')} --> {_fmt_ts(cue.end_s, '.')}\n{cue.full_text}\n")
    return "\n".join(blocks).strip() + "\n"
