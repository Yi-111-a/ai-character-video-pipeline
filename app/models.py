"""Model manifest loader + downloader (SPEC.md s.6).

Reads ``MODEL_MANIFEST.yaml`` and downloads any missing models into ``models/``
via huggingface_hub (resumable, HF_TOKEN-aware, multi-process safe through the
hub's own locking). It checks free disk first, records the resolved revision /
size / local path, and never re-downloads a model that is already present.

This runs mainly on the GPU host (e.g. Colab). On a laptop it is only used to
inspect the manifest; the actual large downloads happen where the models run.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import paths

try:
    import yaml
except ImportError:
    yaml = None


def manifest_path() -> Path:
    return paths.REPO_ROOT / "MODEL_MANIFEST.yaml"


def load_manifest() -> Dict[str, Any]:
    if yaml is None:
        raise RuntimeError("PyYAML required to read MODEL_MANIFEST.yaml")
    p = manifest_path()
    if not p.exists():
        return {"models": {}}
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {"models": {}}


def _free_gb(path: Path) -> float:
    try:
        return shutil.disk_usage(path).free / 2**30
    except Exception:
        return 0.0


def download_one(name: str, spec: Dict[str, Any]) -> Dict[str, Any]:
    repo = spec.get("repo")
    if not repo:
        return {"model": name, "status": "skipped", "reason": "no repo set in manifest"}
    local_dir = paths.models_dir() / (spec.get("local_dir") or name)
    if local_dir.exists() and any(local_dir.iterdir()):
        return {"model": name, "status": "present", "local_dir": str(local_dir)}

    try:
        from huggingface_hub import snapshot_download  # lazy
    except ImportError:
        return {"model": name, "status": "error",
                "reason": "huggingface_hub not installed (pip install huggingface_hub)"}

    free = _free_gb(paths.models_dir().parent if paths.models_dir().exists()
                    else paths.REPO_ROOT)
    if free < float(spec.get("min_free_gb", 5)):
        return {"model": name, "status": "error",
                "reason": f"insufficient disk: {free:.1f} GB free"}

    local_dir.mkdir(parents=True, exist_ok=True)
    path = snapshot_download(
        repo_id=repo, revision=spec.get("revision") or None,
        local_dir=str(local_dir), allow_patterns=spec.get("allow_patterns"),
    )
    size = sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file())
    return {"model": name, "status": "downloaded", "repo": repo,
            "revision": spec.get("revision"), "local_dir": str(path),
            "size_gb": round(size / 2**30, 2)}


def download_models(only: Optional[List[str]] = None) -> Dict[str, Any]:
    manifest = load_manifest()
    models = manifest.get("models", {})
    results = []
    for name, spec in models.items():
        if only and name not in only:
            continue
        print(f"[models] {name} ...", flush=True)
        res = download_one(name, spec or {})
        print(f"[models] {name}: {res['status']} {res.get('reason', '')}", flush=True)
        results.append(res)
    out = paths.EVIDENCE_DIR / "installation" / "models.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"results": results}
