"""Persistent, non-destructive continuity snapshot store."""

from __future__ import annotations

import json
from pathlib import Path

from engine.schema.types import WorldState


class ContinuityStore:
    """Stores per-episode WorldState snapshots without silently overwriting history.

    Files are stored as UTF-8 JSON under ``<base_dir>/<series_id>/ep<NN>_state.json``.
    Existing snapshots are never deleted automatically and cannot be overwritten
    unless ``allow_overwrite=True`` is passed explicitly.
    """

    def __init__(self, base_dir: str | Path) -> None:
        self.base_dir = Path(base_dir)

    def snapshot_path(self, series_id: str, episode: int) -> Path:
        if not series_id or "/" in series_id or "\\" in series_id:
            raise ValueError(f"Invalid series_id: {series_id!r}")
        if episode < 1:
            raise ValueError(f"Episode number must be >= 1, got {episode}")
        return self.base_dir / series_id / f"ep{episode:02d}_state.json"

    def save_state(self, state: WorldState, *, allow_overwrite: bool = False) -> Path:
        path = self.snapshot_path(state.series_id, state.episode)
        if path.exists() and not allow_overwrite:
            raise FileExistsError(
                f"Refusing to overwrite existing snapshot: {path}. "
                "Pass allow_overwrite=True explicitly to replace it."
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(state.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return path

    def load_state(self, series_id: str, episode: int) -> WorldState:
        path = self.snapshot_path(series_id, episode)
        if not path.exists():
            raise FileNotFoundError(f"Continuity snapshot not found: {path}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        return WorldState.from_dict(raw)

    def list_episodes(self, series_id: str) -> list[int]:
        series_dir = self.base_dir / series_id
        if not series_dir.exists():
            return []
        eps: list[int] = []
        for p in sorted(series_dir.glob("ep*_state.json")):
            stem = p.stem  # e.g. ep01_state
            num_part = stem[2:].split("_", 1)[0]
            if num_part.isdigit():
                eps.append(int(num_part))
        return sorted(eps)

    def load_latest(self, series_id: str) -> WorldState | None:
        eps = self.list_episodes(series_id)
        if not eps:
            return None
        return self.load_state(series_id, eps[-1])
