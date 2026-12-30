"""Story-independent editing timeline integrating Phases 1, 3, and 4 (Phase 6).

Supports independent video/audio cuts (J-cut / L-cut), black & silence breaks,
freeze frames, speed ramps, reusable insert shots, opening/closing branding
cards, and series continuity metadata.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from engine.director.planner import DirectorPlan
from engine.editing.pacing import PacingContext, compute_pacing_decision
from engine.schema.types import BeatKind, ProjectSettings, ShotType

TransitionKind = Literal["cut", "crossfade", "dip_black", "silence_cut", "j_cut", "l_cut"]


@dataclass
class BrandingCard:
    """Configurable opening title or closing cliffhanger/next-episode card."""

    kind: Literal["intro", "outro", "recap"]
    series_name: str
    episode_number: int
    headline: str = ""
    duration_s: float = 1.2
    accent_color_hex: str = "#ffd166"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EditClip:
    """Single edited clip on the master timeline with independent A/V offsets."""

    clip_id: str
    shot_id: str
    location_id: str
    shot_type: ShotType
    beat_kind: BeatKind
    start_s: float
    end_s: float
    audio_in_offset_s: float = 0.0  # negative = J-cut (audio leads video)
    audio_out_offset_s: float = 0.0  # positive = L-cut (audio trails past cut)
    transition_in: TransitionKind = "cut"
    transition_dur_s: float = 0.0
    speed_factor: float = 1.0  # >1 speed-up, <1 slow-motion
    freeze_frame_s: float = 0.0
    silence_tail_s: float = 0.0
    is_insert: bool = False
    is_hook: bool = False
    is_cliffhanger: bool = False
    notes: str = ""

    @property
    def duration_s(self) -> float:
        return round(max(0.0, self.end_s - self.start_s), 3)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["duration_s"] = self.duration_s
        return d


@dataclass
class EditTimeline:
    """Master vertical-video edit timeline."""

    series_id: str
    episode: int
    clips: list[EditClip] = field(default_factory=list)
    intro_card: BrandingCard | None = None
    outro_card: BrandingCard | None = None
    recap_card: BrandingCard | None = None
    narrator_voice_id: str = "narrator_main"
    caption_style_id: str = "cinematic_realism"

    @property
    def total_duration_s(self) -> float:
        dur = 0.0
        if self.intro_card:
            dur += self.intro_card.duration_s
        if self.recap_card:
            dur += self.recap_card.duration_s
        if self.clips:
            dur = max(dur, self.clips[-1].end_s)
        if self.outro_card:
            dur += self.outro_card.duration_s
        return round(dur, 3)

    def add_insert_shot(self, after_clip_id: str, insert_clip: EditClip) -> None:
        """Insert a reusable cutaway/insert shot right after ``after_clip_id`` and shift timings."""
        idx = next((i for i, c in enumerate(self.clips) if c.clip_id == after_clip_id), None)
        if idx is None:
            raise KeyError(f"Clip not found: {after_clip_id!r}")
        insert_clip.is_insert = True
        anchor_end = self.clips[idx].end_s
        dur = max(0.3, insert_clip.end_s - insert_clip.start_s)
        insert_clip.start_s = round(anchor_end, 3)
        insert_clip.end_s = round(anchor_end + dur, 3)
        self.clips.insert(idx + 1, insert_clip)
        for j in range(idx + 2, len(self.clips)):
            self.clips[j].start_s = round(self.clips[j].start_s + dur, 3)
            self.clips[j].end_s = round(self.clips[j].end_s + dur, 3)

    def to_dict(self) -> dict[str, Any]:
        return {
            "series_id": self.series_id,
            "episode": self.episode,
            "total_duration_s": self.total_duration_s,
            "narrator_voice_id": self.narrator_voice_id,
            "caption_style_id": self.caption_style_id,
            "intro_card": self.intro_card.to_dict() if self.intro_card else None,
            "recap_card": self.recap_card.to_dict() if self.recap_card else None,
            "outro_card": self.outro_card.to_dict() if self.outro_card else None,
            "clips": [c.to_dict() for c in self.clips],
        }


def build_edit_timeline(
    *,
    director_plan: DirectorPlan,
    project: ProjectSettings,
    episode: int,
    style_pacing: str = "measured",
    caption_style_id: str = "cinematic_realism",
    include_intro_card: bool = False,
    include_outro_card: bool = False,
    include_recap: bool = False,
    speech_words_per_sec: float = 2.4,
    audio_j_cut_lead_s: float = 0.25,
    audio_l_cut_trail_s: float = 0.30,
) -> EditTimeline:
    """Assemble an ``EditTimeline`` from a Phase 3 ``DirectorPlan`` and pacing rules."""
    shots = director_plan.scene_plan.shots
    clips: list[EditClip] = []
    cursor = 0.0

    for idx, sh in enumerate(shots):
        cam = director_plan.camera_specs.get(sh.shot_id)
        is_hook = idx == 0
        is_cliff = idx == len(shots) - 1 and len(shots) > 1
        decision = compute_pacing_decision(
            PacingContext(
                beat_kind=sh.beat_kind,
                importance=0.75 if (is_hook or is_cliff) else 0.55,
                emotion_intensity=0.80 if sh.beat_kind == "reaction" else 0.48,
                tension=0.80 if is_cliff else (0.65 if sh.silent_beat else 0.45),
                speech_words_per_sec=speech_words_per_sec,
                is_silent_action=(sh.beat_kind == "silent_action" or sh.silent_beat),
                camera_motion=(cam.motion if cam else "static"),
                style_pacing=style_pacing,
                is_hook=is_hook,
                is_cliffhanger=is_cliff,
            )
        )
        base_dur = max(0.8, sh.end_s - sh.start_s)
        dur = round(base_dur * decision.duration_multiplier, 3)

        trans_in: TransitionKind = "cut"
        trans_dur = 0.0
        a_in = 0.0
        a_out = 0.0

        dir_trans = director_plan.transitions.get(sh.shot_id)
        if dir_trans and dir_trans.kind == "crossfade":
            trans_in = "crossfade"
            trans_dur = dir_trans.duration_s
        elif decision.recommended_transition == "j_cut" and idx > 0:
            trans_in = "j_cut"
            a_in = -abs(audio_j_cut_lead_s)
        elif decision.recommended_transition == "l_cut" and idx < len(shots) - 1:
            trans_in = "l_cut"
            a_out = abs(audio_l_cut_trail_s)
        elif decision.recommended_transition == "dip_black" and is_cliff:
            trans_in = "dip_black"
            trans_dur = 0.45

        clips.append(
            EditClip(
                clip_id=f"c{idx + 1:02d}",
                shot_id=sh.shot_id,
                location_id=sh.location_id,
                shot_type=sh.shot_type,
                beat_kind=sh.beat_kind,
                start_s=round(cursor, 3),
                end_s=round(cursor + dur, 3),
                audio_in_offset_s=round(a_in, 3),
                audio_out_offset_s=round(a_out, 3),
                transition_in=trans_in,
                transition_dur_s=trans_dur,
                silence_tail_s=decision.allow_silence_tail_s,
                is_hook=is_hook,
                is_cliffhanger=is_cliff,
                notes=decision.rationale,
            )
        )
        cursor += dur + decision.allow_silence_tail_s

    intro = BrandingCard("intro", project.series_name, episode, headline=f"Bölüm {episode}", duration_s=1.0) if include_intro_card else None
    recap = BrandingCard("recap", project.series_name, episode, headline="Önceki Bölümde", duration_s=1.8) if include_recap else None
    outro = BrandingCard("outro", project.series_name, episode, headline="Devam Edecek…", duration_s=1.2) if include_outro_card else None

    return EditTimeline(
        series_id=project.series_id,
        episode=episode,
        clips=clips,
        intro_card=intro,
        recap_card=recap,
        outro_card=outro,
        narrator_voice_id=project.narrator_voice_id,
        caption_style_id=caption_style_id,
    )
