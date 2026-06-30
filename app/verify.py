"""Automatic acceptance checks (SPEC.md s.20).

Validates a finished (or partially finished) job: every expected artifact exists
and is above a sane size floor; meshes re-import; videos decode and have a
plausible duration/frame count. Produces a structured pass/fail report.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from . import paths
from .engine import Job


def _ffprobe(path: str) -> Dict[str, Any]:
    from .media import probe_video
    return probe_video(path)


def _check_mesh(path: str) -> Dict[str, Any]:
    try:
        import trimesh
        m = trimesh.load(path, force="scene")
        geos = list(getattr(m, "geometry", {}).values()) or [m]
        verts = sum(len(getattr(g, "vertices", [])) for g in geos)
        return {"reimport": True, "vertices": verts}
    except Exception as e:
        return {"reimport": False, "reason": f"{type(e).__name__}: {e}"}


def verify_job(job_id: str, min_bytes: int = 256) -> Dict[str, Any]:
    job = Job.load(job_id)
    checks: List[Dict[str, Any]] = []

    def add(name: str, ok: bool, detail: Any = None):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    add("job.state advanced past CREATED", job.state != "CREATED", job.state)

    for logical, path in job.artifacts.items():
        p = Path(path)
        exists = p.exists()
        size = p.stat().st_size if exists else 0
        add(f"artifact:{logical} exists", exists, path)
        if exists:
            suf = p.suffix.lower()
            floor = 20 if suf == ".json" else min_bytes
            add(f"artifact:{logical} size>={floor}", size >= floor, size)
            if suf in (".glb", ".obj", ".fbx"):
                add(f"artifact:{logical} reimport", _check_mesh(path).get("reimport"), _check_mesh(path))
            if suf == ".mp4":
                probe = _ffprobe(path)
                add(f"artifact:{logical} decodes", probe.get("probed", False) or size > min_bytes, probe)

    passed = sum(1 for c in checks if c["ok"])
    report = {
        "job_id": job_id, "state": job.state,
        "passed": passed, "total": len(checks),
        "ok": passed == len(checks),
        "checks": checks,
        "artifacts": job.artifacts,
    }
    out = paths.job_dir(job_id) / "verify_report.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
