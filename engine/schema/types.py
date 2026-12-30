"""Story-independent schema definitions for Phase 1.

Zero external dependencies (Python stdlib only). Every dataclass supports
JSON-friendly ``to_dict()`` and ``from_dict()`` serialization so the same
contracts can be shared with the TypeScript/Remotion renderer.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

AngleName = Literal["front", "back", "side", "three_quarter"]
FaceMode = Literal["flat", "two_tone"]
ShotType = Literal[
    "establishing",
    "wide",
    "medium",
    "closeup",
    "extreme_closeup",
    "ots",
    "tracking",
    "pov",
    "low_angle",
    "high_angle",
    "insert",
]
BeatKind = Literal["direct", "reaction", "symbolic", "silent_action", "atmosphere"]


@dataclass
class CharacterOutfit:
    """Named outfit variant belonging to a CharacterSheet."""

    outfit_id: str
    primary_color: str
    secondary_color: str = ""
    description: str = ""
    accessories: list[str] = field(default_factory=list)


@dataclass
class CharacterSheet:
    """Central immutable visual identity definition for a character."""

    character_id: str
    name: str
    skin_color: str
    hair_color: str
    hair_style: str
    ink_color: str = "#241726"
    face_mode: FaceMode = "flat"
    head_height_ratio: float = 0.285  # ~3.5 head-heights tall
    head_hw_ratio: float = 0.94
    limb_thickness_ratio: float = 0.055
    allow_blush: bool = False
    allow_eye_highlights: bool = False
    supported_angles: list[AngleName] = field(
        default_factory=lambda: ["front", "back", "side", "three_quarter"]
    )
    outfits: dict[str, CharacterOutfit] = field(default_factory=dict)
    default_outfit_id: str = "default"
    immutable_traits: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CharacterSheet":
        outfits_raw = data.get("outfits", {})
        outfits = {
            k: (v if isinstance(v, CharacterOutfit) else CharacterOutfit(**v))
            for k, v in outfits_raw.items()
        }
        return cls(**{**data, "outfits": outfits})


@dataclass
class LocationSheet:
    """Architectural and prop-layout definition for a reusable location."""

    location_id: str
    name: str
    floor_count: int | None = None
    door_numbers: dict[str, str] = field(default_factory=dict)  # door_id -> label e.g. "6B"
    fixed_props: list[str] = field(default_factory=list)
    wall_palette: list[str] = field(default_factory=list)
    lighting_anchors: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LocationSheet":
        return cls(**data)


@dataclass
class StyleProfile:
    """Genre-level look, camera, lighting, audio, and caption defaults."""

    style_id: str
    name: str
    captions_enabled_default: bool = False
    palette: dict[str, str] = field(default_factory=dict)
    lighting_preset: str = "day"
    pacing: Literal["slow", "measured", "energetic"] = "measured"
    camera_language: list[str] = field(default_factory=list)
    allow_film_grain: bool = False
    audio_mood: str = "neutral"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StyleProfile":
        return cls(**data)


@dataclass
class HardwareProfile:
    """Target render budget profile (e.g. RTX 4070 Laptop 8 GB VRAM / 32 GB RAM)."""

    profile_name: str = "rtx-4070-laptop"
    vram_gb: float = 8.0
    ram_gb: float = 32.0
    preview_width: int = 540
    preview_height: int = 960
    final_width: int = 1080
    final_height: int = 1920
    allow_2k_export: bool = True
    staged_render: bool = True
    enable_cache: bool = True
    never_auto_delete_outputs: bool = True
    min_free_disk_gb: float = 10.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HardwareProfile":
        return cls(**data)


@dataclass
class ProjectSettings:
    """Series-wide configuration separated from episode-specific inputs."""

    series_id: str
    series_name: str
    default_style_profile: str
    fps: int = 30
    single_narrator_only: bool = True
    narrator_voice_id: str = "narrator_main"
    captions_enabled_override: bool | None = None
    hardware_profile: HardwareProfile = field(default_factory=HardwareProfile)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProjectSettings":
        hp = data.get("hardware_profile")
        if isinstance(hp, dict):
            hp = HardwareProfile(**hp)
        elif hp is None:
            hp = HardwareProfile()
        return cls(**{**data, "hardware_profile": hp})


@dataclass
class CreativeBrief:
    """Optional user-provided creative guidance for a single episode."""

    desired_feeling: str = ""
    must_show: list[str] = field(default_factory=list)
    custom_scenes: list[str] = field(default_factory=list)
    avoid: list[str] = field(default_factory=list)
    camera_notes: str = ""
    lighting_and_audio_notes: str = ""
    ending_direction: str = ""
    allow_silent_beats: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CreativeBrief":
        return cls(**data)


@dataclass
class EpisodeBrief:
    """Episode input contract: voiceover mandatory, creative brief optional."""

    series_id: str
    episode: int
    narrator_voice_path: str
    words_timing_path: str | None = None
    style_profile_override: str | None = None
    captions_enabled_override: bool | None = None
    extra_tts_voices: list[str] = field(default_factory=list)  # rejected if single_narrator_only
    creative_brief: CreativeBrief | None = None
    prev_state_path: str | None = None
    carry_over_clues: list[str] = field(default_factory=list)
    episode_goal: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EpisodeBrief":
        cb = data.get("creative_brief")
        if isinstance(cb, dict):
            cb = CreativeBrief(**cb)
        return cls(**{**data, "creative_brief": cb})


@dataclass
class ObjectState:
    """Tracked state of a physical object/prop across scenes and episodes."""

    object_id: str
    label: str
    status: Literal["present", "held", "stored", "lost", "destroyed"] = "present"
    location_id: str | None = None
    holder_character_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ObjectState":
        return cls(**data)


@dataclass
class CharacterRuntimeState:
    """Tracked runtime state of a character at a moment in story time."""

    character_id: str
    location_id: str
    outfit_id: str
    pose: Literal["standing", "sitting", "walking", "running", "lying"] = "standing"
    angle: AngleName = "front"
    held_objects: list[str] = field(default_factory=list)
    knowledge: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CharacterRuntimeState":
        return cls(**data)


@dataclass
class WorldState:
    """Serializable continuity snapshot carried across scenes and episodes."""

    series_id: str
    episode: int
    story_time_label: str = ""
    story_day_index: int = 0
    characters: dict[str, CharacterRuntimeState] = field(default_factory=dict)
    objects: dict[str, ObjectState] = field(default_factory=dict)
    doors: dict[str, Literal["open", "closed", "locked"]] = field(default_factory=dict)
    door_labels: dict[str, str] = field(default_factory=dict)  # door_id -> displayed label
    clues: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WorldState":
        chars = {
            k: (v if isinstance(v, CharacterRuntimeState) else CharacterRuntimeState(**v))
            for k, v in data.get("characters", {}).items()
        }
        objs = {
            k: (v if isinstance(v, ObjectState) else ObjectState(**v))
            for k, v in data.get("objects", {}).items()
        }
        return cls(**{**data, "characters": chars, "objects": objs})


@dataclass
class SceneEvent:
    """Explicit event linking visual action, continuity changes, and future Foley audio."""

    event_type: str  # e.g. object_transfer, outfit_change, door_open, door_slam, button_press
    time_s: float
    actor_id: str | None = None
    target_id: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass
class ShotPlan:
    """Single shot within a ScenePlan (supports silent and symbolic beats)."""

    shot_id: str
    start_s: float
    end_s: float
    location_id: str
    shot_type: ShotType = "medium"
    beat_kind: BeatKind = "direct"
    characters_present: list[str] = field(default_factory=list)
    outfit_overrides: dict[str, str] = field(default_factory=dict)
    visible_doors: dict[str, str] = field(default_factory=dict)  # door_id -> displayed label
    visible_objects: list[str] = field(default_factory=list)
    events: list[SceneEvent] = field(default_factory=list)
    silent_beat: bool = False
    notes: str = ""


@dataclass
class ScenePlan:
    """Director output describing an episode's shot sequence and state transitions."""

    series_id: str
    episode: int
    shots: list[ShotPlan] = field(default_factory=list)
    initial_state: WorldState | None = None
    final_state: WorldState | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ScenePlan":
        shots = []
        for s in data.get("shots", []):
            events = [
                e if isinstance(e, SceneEvent) else SceneEvent(**e)
                for e in s.get("events", [])
            ]
            shots.append(ShotPlan(**{**s, "events": events}))
        init_s = data.get("initial_state")
        fin_s = data.get("final_state")
        return cls(
            series_id=data["series_id"],
            episode=data["episode"],
            shots=shots,
            initial_state=WorldState.from_dict(init_s) if isinstance(init_s, dict) else init_s,
            final_state=WorldState.from_dict(fin_s) if isinstance(fin_s, dict) else fin_s,
        )


def resolve_captions_enabled(
    style: StyleProfile,
    project: ProjectSettings,
    episode: EpisodeBrief,
) -> bool:
    """Resolve captions toggle with precedence: EpisodeBrief > ProjectSettings > StyleProfile."""
    if episode.captions_enabled_override is not None:
        return episode.captions_enabled_override
    if project.captions_enabled_override is not None:
        return project.captions_enabled_override
    return style.captions_enabled_default
