"""
Cross-episode SeriesBible & SharedAssetRegistry.

Solves recurring drift across episodes (e.g. a phone photo, room layout,
door number, or character palette changing unexpectedly between Ep 1 and Ep 2).
"""
from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class CharacterLock:
    character_id: str
    display_name: str
    palette: Dict[str, str]
    hair_style: str = "swept"
    mustache: bool = False
    default_outfit: str = "jacket"
    neck_mode: str = "none"
    proportions_version: str = "v5"


@dataclass
class LocationLock:
    location_id: str
    display_name: str
    door_numbers: List[str] = field(default_factory=list)
    lighting_palette: Dict[str, str] = field(default_factory=dict)
    blueprint: Dict[str, Any] = field(default_factory=dict)
    key_props: List[str] = field(default_factory=list)


@dataclass
class SharedAssetRecord:
    asset_id: str
    kind: str  # phone_photo | framed_photo | prop_closeup | scene_plate | end_state_frame
    source_episode: int
    rel_path: str
    sha256: str
    recipe_hash: Optional[str] = None
    description: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EpisodeSummary:
    episode: int
    title: str
    end_location: str
    end_time_label: str = ""
    door_states: Dict[str, str] = field(default_factory=dict)
    held_props: Dict[str, List[str]] = field(default_factory=dict)
    active_clues: List[str] = field(default_factory=list)
    registered_assets: List[str] = field(default_factory=list)
    cliffhanger: str = ""


@dataclass
class ValidationReport:
    ok: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "errors": self.errors, "warnings": self.warnings}


class SeriesBible:
    """Persistent cross-episode memory and frozen visual asset registry."""

    def __init__(
        self,
        series_id: str,
        title: str,
        root_dir: Path,
        narrator_voice_id: str = "default",
        caption_locale: str = "tr-TR",
        ink_style: str = "warm_brush_v6",
    ) -> None:
        self.series_id = series_id
        self.title = title
        self.root_dir = Path(root_dir)
        self.narrator_voice_id = narrator_voice_id
        self.caption_locale = caption_locale
        self.ink_style = ink_style
        self.characters: Dict[str, CharacterLock] = {}
        self.locations: Dict[str, LocationLock] = {}
        self.shared_assets: Dict[str, SharedAssetRecord] = {}
        self.episodes: List[EpisodeSummary] = []

    @property
    def bible_path(self) -> Path:
        return self.root_dir / "series_bible.json"

    @property
    def assets_dir(self) -> Path:
        return self.root_dir / "shared_assets"

    def lock_character(self, lock: CharacterLock) -> None:
        self.characters[lock.character_id] = lock

    def lock_location(self, lock: LocationLock) -> None:
        self.locations[lock.location_id] = lock

    def record_episode(self, summary: EpisodeSummary) -> None:
        self.episodes = [e for e in self.episodes if e.episode != summary.episode]
        self.episodes.append(summary)
        self.episodes.sort(key=lambda e: e.episode)

    def register_shared_asset(
        self,
        asset_id: str,
        source_file: Path,
        kind: str,
        source_episode: int,
        description: str = "",
        recipe_hash: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        copy_into_registry: bool = True,
    ) -> SharedAssetRecord:
        src = Path(source_file)
        if not src.exists():
            raise FileNotFoundError(f"Shared asset source not found: {src}")
        self.assets_dir.mkdir(parents=True, exist_ok=True)
        dest = self.assets_dir / f"{asset_id}{src.suffix.lower()}"
        if copy_into_registry and src.resolve() != dest.resolve():
            shutil.copy2(src, dest)
            target = dest
        else:
            target = src
        rel = str(target.relative_to(self.root_dir)) if target.is_relative_to(self.root_dir) else str(target)
        rec = SharedAssetRecord(
            asset_id=asset_id,
            kind=kind,
            source_episode=source_episode,
            rel_path=rel,
            sha256=sha256_file(target),
            recipe_hash=recipe_hash,
            description=description,
            metadata=metadata or {},
        )
        self.shared_assets[asset_id] = rec
        return rec

    def get_shared_asset(self, asset_id: str, verify_hash: bool = True) -> Path:
        if asset_id not in self.shared_assets:
            raise KeyError(f"Unknown shared asset_id: {asset_id}")
        rec = self.shared_assets[asset_id]
        p = Path(rec.rel_path)
        full = p if p.is_absolute() else (self.root_dir / p)
        if not full.exists():
            raise FileNotFoundError(f"Locked shared asset file missing: {full}")
        if verify_hash and sha256_file(full) != rec.sha256:
            raise ValueError(f"Shared asset hash mismatch for '{asset_id}' — file was altered!")
        return full

    def latest_episode(self) -> Optional[EpisodeSummary]:
        return self.episodes[-1] if self.episodes else None

    def validate_episode_plan(self, plan: Dict[str, Any]) -> ValidationReport:
        """
        Validate a candidate episode plan against the locked SeriesBible:
        - Checks narrator voice consistency
        - Checks character palette/identity locks
        - Checks location door numbers & lighting palette locks
        - Checks referenced shared assets exist and have matching SHA-256
        - Warns if a shot declares `reuses_asset_from` without pointing to a locked `shared_asset_id`
        """
        errors: List[str] = []
        warnings: List[str] = []

        if plan.get("narrator_voice_id") and plan["narrator_voice_id"] != self.narrator_voice_id:
            errors.append(
                f"Narrator mismatch: expected '{self.narrator_voice_id}', got '{plan['narrator_voice_id']}'."
            )

        for cid, cdata in plan.get("characters", {}).items():
            if cid in self.characters:
                locked = self.characters[cid]
                for key, val in cdata.get("palette", {}).items():
                    if key in locked.palette and locked.palette[key].lower() != str(val).lower():
                        errors.append(
                            f"Character '{cid}' palette drift on '{key}': locked={locked.palette[key]}, got={val}."
                        )
                if "hair_style" in cdata and cdata["hair_style"] != locked.hair_style:
                    errors.append(
                        f"Character '{cid}' hair_style drift: locked={locked.hair_style}, got={cdata['hair_style']}."
                    )

        for lid, ldata in plan.get("locations", {}).items():
            if lid in self.locations:
                locked = self.locations[lid]
                if "door_numbers" in ldata and list(ldata["door_numbers"]) != list(locked.door_numbers):
                    errors.append(
                        f"Location '{lid}' door_numbers drift: locked={locked.door_numbers}, got={ldata['door_numbers']}."
                    )
                for key, val in ldata.get("lighting_palette", {}).items():
                    if key in locked.lighting_palette and locked.lighting_palette[key].lower() != str(val).lower():
                        errors.append(
                            f"Location '{lid}' lighting drift on '{key}': locked={locked.lighting_palette[key]}, got={val}."
                        )

        for shot in plan.get("shots", []):
            sid = shot.get("id", "<unnamed>")
            asset_id = shot.get("shared_asset_id")
            if asset_id:
                try:
                    self.get_shared_asset(asset_id, verify_hash=True)
                except (KeyError, FileNotFoundError, ValueError) as exc:
                    errors.append(f"Shot '{sid}' shared_asset_id invalid: {exc}")
            elif shot.get("references_previous_scene"):
                warnings.append(
                    f"Shot '{sid}' references a previous episode scene/photo without a locked shared_asset_id — visual drift risk!"
                )

        return ValidationReport(ok=len(errors) == 0, errors=errors, warnings=warnings)

    def save(self) -> Path:
        self.root_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "series_id": self.series_id,
            "title": self.title,
            "narrator_voice_id": self.narrator_voice_id,
            "caption_locale": self.caption_locale,
            "ink_style": self.ink_style,
            "characters": {k: asdict(v) for k, v in self.characters.items()},
            "locations": {k: asdict(v) for k, v in self.locations.items()},
            "shared_assets": {k: asdict(v) for k, v in self.shared_assets.items()},
            "episodes": [asdict(e) for e in self.episodes],
        }
        self.bible_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return self.bible_path

    @classmethod
    def load(cls, bible_path: Path) -> "SeriesBible":
        p = Path(bible_path)
        data = json.loads(p.read_text(encoding="utf-8"))
        sb = cls(
            series_id=data["series_id"],
            title=data["title"],
            root_dir=p.parent,
            narrator_voice_id=data.get("narrator_voice_id", "default"),
            caption_locale=data.get("caption_locale", "tr-TR"),
            ink_style=data.get("ink_style", "warm_brush_v6"),
        )
        for k, v in data.get("characters", {}).items():
            sb.characters[k] = CharacterLock(**v)
        for k, v in data.get("locations", {}).items():
            sb.locations[k] = LocationLock(**v)
        for k, v in data.get("shared_assets", {}).items():
            sb.shared_assets[k] = SharedAssetRecord(**v)
        for e in data.get("episodes", []):
            sb.episodes.append(EpisodeSummary(**e))
        return sb
