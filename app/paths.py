"""Filesystem layout helpers for runs, evidence and models.

Every job gets an isolated directory under ``runs/<job_id>/`` so that artifacts,
logs and the persisted ``job.json`` never collide between jobs.
"""
from __future__ import annotations

import os
from pathlib import Path

# Repo root = parent of the ``app`` package directory.
REPO_ROOT = Path(__file__).resolve().parent.parent

RUNS_DIR = REPO_ROOT / "runs"
EVIDENCE_DIR = REPO_ROOT / "evidence"
MODELS_DIR = REPO_ROOT / "models"
CONFIGS_DIR = REPO_ROOT / "configs"
WORKFLOWS_DIR = REPO_ROOT / "workflows"
BLENDER_SCRIPTS_DIR = REPO_ROOT / "blender"


def runs_dir() -> Path:
    """Root for all job run directories (override with PIPELINE_RUNS_DIR)."""
    return Path(os.environ.get("PIPELINE_RUNS_DIR", RUNS_DIR))


def job_dir(job_id: str) -> Path:
    return runs_dir() / job_id


def job_json(job_id: str) -> Path:
    return job_dir(job_id) / "job.json"


def stage_dir(job_id: str, stage: str) -> Path:
    return job_dir(job_id) / "stages" / stage


def logs_dir(job_id: str) -> Path:
    return job_dir(job_id) / "logs"


def artifacts_dir(job_id: str) -> Path:
    return job_dir(job_id) / "artifacts"


def ensure_job_dirs(job_id: str) -> None:
    for d in (job_dir(job_id), stage_dir(job_id, "_"), logs_dir(job_id), artifacts_dir(job_id)):
        d.parent.mkdir(parents=True, exist_ok=True)
        d.mkdir(parents=True, exist_ok=True)


def models_dir() -> Path:
    return Path(os.environ.get("PIPELINE_MODELS_DIR", MODELS_DIR))
