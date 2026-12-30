"""Central 15-stage production pipeline orchestrator with retry and checkpoint/resume (Phase 7)."""

from __future__ import annotations

import json
import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable


@dataclass
class StageRecord:
    """Execution telemetry for one pipeline stage."""

    stage_name: str
    status: str  # "completed" | "failed" | "skipped_cached"
    attempts: int
    duration_s: float
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PipelineContext:
    """Shared mutable state passed across pipeline stages."""

    run_id: str
    output_dir: Path
    artifacts: dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineStage:
    """Named stage callable with retry policy."""

    name: str
    fn: Callable[[PipelineContext], Any]
    max_retries: int = 1


class ProductionPipeline:
    """Runs ordered stages with checkpoint/resume, retries, timing, and history logging."""

    def __init__(self, *, run_id: str, output_dir: str | Path, stages: list[PipelineStage]) -> None:
        self.run_id = run_id
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.stages = stages
        self.checkpoint_path = self.output_dir / "pipeline_checkpoint.json"
        self.history_path = self.output_dir / "pipeline_history.jsonl"

    def _load_checkpoint(self) -> set[str]:
        if not self.checkpoint_path.exists():
            return set()
        try:
            data = json.loads(self.checkpoint_path.read_text(encoding="utf-8"))
            return set(data.get("completed_stages", []))
        except Exception:  # noqa: BLE001
            return set()

    def _save_checkpoint(self, completed: list[str], failed_stage: str | None = None) -> None:
        payload = {
            "run_id": self.run_id,
            "completed_stages": completed,
            "failed_stage": failed_stage,
            "updated_at_epoch": round(time.time(), 3),
        }
        self.checkpoint_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def _append_history(self, rec: StageRecord) -> None:
        with open(self.history_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"run_id": self.run_id, **rec.to_dict()}, ensure_ascii=False) + "\n")

    def run(self, *, resume: bool = True, initial_artifacts: dict[str, Any] | None = None) -> dict[str, Any]:
        ctx = PipelineContext(run_id=self.run_id, output_dir=self.output_dir, artifacts=dict(initial_artifacts or {}))
        done_set = self._load_checkpoint() if resume else set()
        completed_list = list(done_set)
        records: list[StageRecord] = []
        t_all = time.perf_counter()

        for stage in self.stages:
            if resume and stage.name in done_set:
                rec = StageRecord(stage.name, "skipped_cached", attempts=0, duration_s=0.0)
                records.append(rec)
                self._append_history(rec)
                continue

            last_err: str | None = None
            attempts = 0
            t0 = time.perf_counter()
            succeeded = False
            for attempt in range(1, max(1, stage.max_retries) + 1):
                attempts = attempt
                try:
                    result = stage.fn(ctx)
                    if result is not None:
                        ctx.artifacts[stage.name] = result
                    succeeded = True
                    break
                except Exception as exc:  # noqa: BLE001
                    last_err = f"{type(exc).__name__}: {exc}"
                    if attempt == stage.max_retries:
                        ctx.artifacts[f"{stage.name}_traceback"] = traceback.format_exc()

            dur = round(time.perf_counter() - t0, 4)
            if succeeded:
                rec = StageRecord(stage.name, "completed", attempts=attempts, duration_s=dur)
                records.append(rec)
                self._append_history(rec)
                if stage.name not in completed_list:
                    completed_list.append(stage.name)
                self._save_checkpoint(completed_list, failed_stage=None)
            else:
                rec = StageRecord(stage.name, "failed", attempts=attempts, duration_s=dur, error=last_err)
                records.append(rec)
                self._append_history(rec)
                self._save_checkpoint(completed_list, failed_stage=stage.name)
                return {
                    "run_id": self.run_id,
                    "success": False,
                    "failed_stage": stage.name,
                    "error": last_err,
                    "total_duration_s": round(time.perf_counter() - t_all, 4),
                    "records": [r.to_dict() for r in records],
                    "artifacts": ctx.artifacts,
                }

        return {
            "run_id": self.run_id,
            "success": True,
            "failed_stage": None,
            "total_duration_s": round(time.perf_counter() - t_all, 4),
            "records": [r.to_dict() for r in records],
            "artifacts": ctx.artifacts,
        }
