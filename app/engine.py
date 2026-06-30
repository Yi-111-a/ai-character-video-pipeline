"""Pipeline engine: orchestrates stages with caching, resume and persistence.

Responsibilities (SPEC.md s.8):
  * create/load a job and its ``runs/<job_id>/`` directory;
  * run stages in order (or from a chosen stage), skipping ones already done
    whose outputs still exist and whose config is unchanged (cache);
  * persist ``job.json`` after every stage so a crash/interruption resumes from
    the last successful state;
  * capture per-stage stdout/stderr to ``runs/<job_id>/logs/<stage>.log``,
    timing, provider+version, and the synthetic flag;
  * stop cleanly (not FAIL) when a *blockable* stage's provider is unavailable.
"""
from __future__ import annotations

import json
import time
import traceback
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import paths
from .config import Config, load_config
from .hashing import hash_obj
from .providers.base import ProviderResult, ProviderUnavailable, StageContext
from .state import JobState, is_at_least
from . import providers as _providers  # noqa: F401  (populate provider registry)
from .stages import STAGES, Stage, stages_from


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Job:
    job_id: str
    config: Dict[str, Any]
    state: str = JobState.CREATED.value
    artifacts: Dict[str, str] = field(default_factory=dict)
    stages: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)
    version: str = "0.1.0"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id, "version": self.version,
            "created_at": self.created_at, "updated_at": self.updated_at,
            "state": self.state, "artifacts": self.artifacts,
            "stages": self.stages, "config": self.config,
        }

    def save(self) -> None:
        self.updated_at = _now()
        paths.ensure_job_dirs(self.job_id)
        paths.job_json(self.job_id).write_text(
            json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, job_id: str) -> "Job":
        data = json.loads(paths.job_json(job_id).read_text(encoding="utf-8"))
        return cls(
            job_id=data["job_id"], config=data.get("config", {}),
            state=data.get("state", JobState.CREATED.value),
            artifacts=data.get("artifacts", {}), stages=data.get("stages", {}),
            created_at=data.get("created_at", _now()),
            updated_at=data.get("updated_at", _now()),
            version=data.get("version", "0.1.0"),
        )


class Engine:
    def __init__(self, config: Optional[Config] = None):
        self.config = config or load_config()

    # ---- job lifecycle ----
    def create_job(self, job_id: Optional[str] = None) -> Job:
        job_id = job_id or ("job_" + uuid.uuid4().hex[:10])
        job = Job(job_id=job_id, config=self.config.to_dict())
        paths.ensure_job_dirs(job_id)
        job.save()
        return job

    def get_or_create(self, job_id: Optional[str]) -> Job:
        if job_id and paths.job_json(job_id).exists():
            job = Job.load(job_id)
            # the live config overrides the stored one (lets you tweak + resume)
            job.config = self.config.to_dict()
            return job
        return self.create_job(job_id)

    # ---- caching ----
    def _config_hash(self) -> str:
        return hash_obj(self.config.to_dict())

    def _is_cached(self, job: Job, stage: Stage, force: bool) -> bool:
        if force:
            return False
        rec = job.stages.get(stage.name)
        if not rec or rec.get("status") != "done":
            return False
        if rec.get("config_hash") != self._config_hash():
            return False
        for p in (rec.get("outputs") or {}).values():
            if not Path(p).exists():
                return False
        return True

    # ---- run ----
    def run(self, job: Job, from_stage: Optional[str] = None,
            only_stage: Optional[str] = None, force: bool = False) -> Job:
        plan: List[Stage] = stages_from(from_stage) if from_stage else list(STAGES)
        if only_stage:
            plan = [s for s in plan if s.name == only_stage]

        for stage in plan:
            if self._is_cached(job, stage, force):
                job.stages[stage.name]["status"] = "cached"
                self._log_console(f"[{stage.name}] CACHED -> {stage.to_state.value}")
                if is_at_least(JobState(job.state), stage.to_state) is False:
                    job.state = stage.to_state.value
                job.save()
                continue

            workdir = paths.stage_dir(job.job_id, stage.name)
            workdir.mkdir(parents=True, exist_ok=True)
            log_path = paths.logs_dir(job.job_id) / f"{stage.name}.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_fh = log_path.open("a", encoding="utf-8")

            def log(msg: str, _fh=log_fh, _name=stage.name):
                line = msg if msg.endswith("\n") else msg + "\n"
                _fh.write(line)
                _fh.flush()

            ctx = StageContext(
                job_id=job.job_id, stage=stage.name, config=self.config,
                artifacts=job.artifacts, workdir=workdir,
                models_dir=paths.models_dir(), log=log,
            )
            self._log_console(f"[{stage.name}] RUN -> {stage.to_state.value}")
            t0 = time.time()
            rec: Dict[str, Any] = {
                "status": "running", "started_at": _now(),
                "config_hash": self._config_hash(),
            }
            job.stages[stage.name] = rec
            job.save()

            try:
                result: ProviderResult = stage.run(ctx)
            except ProviderUnavailable as e:
                log_fh.close()
                rec.update(status="blocked", ended_at=_now(),
                           seconds=round(time.time() - t0, 2), error=str(e))
                job.save()
                if stage.blockable:
                    # Skip cleanly (not FAIL) and keep going. The stage produced no
                    # artifacts; downstream stages treat them as optional. Re-running
                    # on a capable host (e.g. Colab) retries this stage because its
                    # status is 'blocked', not 'done'.
                    self._log_console(
                        f"[{stage.name}] BLOCKED (provider unavailable): {e}\n"
                        f"  -> skipping; resume on a GPU host with ComfyUI: "
                        f"python -m app stage --job-id {job.job_id} --from {stage.name}")
                    continue
                job.state = JobState.FAILED.value
                job.save()
                raise
            except Exception as e:  # genuine failure
                tb = traceback.format_exc()
                log(tb)
                log_fh.close()
                rec.update(status="failed", ended_at=_now(),
                           seconds=round(time.time() - t0, 2),
                           error=f"{type(e).__name__}: {e}")
                job.state = JobState.FAILED.value
                job.save()
                self._log_console(f"[{stage.name}] FAILED: {type(e).__name__}: {e}")
                raise
            finally:
                if not log_fh.closed:
                    log_fh.close()

            result.merge_into(job.artifacts)
            rec.update(
                status="done", ended_at=_now(), seconds=round(time.time() - t0, 2),
                provider=result.provider, provider_version=result.version,
                synthetic=result.synthetic, outputs=dict(result.artifacts),
                metadata=result.metadata,
            )
            job.state = stage.to_state.value
            job.save()
            tag = " (SYNTHETIC)" if result.synthetic else ""
            self._log_console(f"[{stage.name}] DONE in {rec['seconds']}s "
                              f"via {result.provider}{tag}")

        return job

    @staticmethod
    def _log_console(msg: str) -> None:
        print(msg, flush=True)
