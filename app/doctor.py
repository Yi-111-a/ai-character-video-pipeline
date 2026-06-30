"""Environment doctor (SPEC.md s.5, subagent A).

Detects OS/GPU/CUDA/disk and the external tools the pipeline needs, probes a
local ComfyUI, lists which providers are available here, and writes a machine
report to ``evidence/environment/environment.json``. Safe to run anywhere; it
never installs anything.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict

from . import paths
from .backends import find_blender


def _run(cmd: list[str], timeout: float = 15.0) -> str:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        return (p.stdout or p.stderr or "").strip()
    except Exception as e:
        return f"<error: {type(e).__name__}: {e}>"


def _which(name: str) -> str | None:
    return shutil.which(name)


def _gpu_info() -> Dict[str, Any]:
    smi = shutil.which("nvidia-smi")
    if not smi:
        return {"available": False, "reason": "nvidia-smi not found"}
    q = _run([smi, "--query-gpu=name,memory.total,memory.free,driver_version",
              "--format=csv,noheader,nounits"])
    gpus = []
    for line in q.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 4:
            gpus.append({"name": parts[0], "vram_total_mb": _int(parts[1]),
                         "vram_free_mb": _int(parts[2]), "driver": parts[3]})
    return {"available": bool(gpus), "gpus": gpus, "raw": q}


def _int(s: str):
    try:
        return int(float(s))
    except Exception:
        return None


def _disk() -> Dict[str, Any]:
    out = {}
    for label, root in (("repo", str(paths.REPO_ROOT)),):
        try:
            total, used, free = shutil.disk_usage(root)
            out[label] = {"path": root, "free_gb": round(free / 2**30, 1),
                          "total_gb": round(total / 2**30, 1)}
        except Exception as e:
            out[label] = {"error": str(e)}
    return out


def _comfyui() -> Dict[str, Any]:
    try:
        from .providers.comfyui import ComfyUIClient
        url = os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188")
        return {"url": url, "reachable": ComfyUIClient(url).health()}
    except Exception as e:
        return {"error": str(e)}


def _providers() -> Dict[str, Any]:
    from .providers.base import list_providers, get_provider
    out: Dict[str, Any] = {}
    for (kind, name) in sorted(list_providers().keys()):
        try:
            ok, why = get_provider(kind, name).available()
        except Exception as e:
            ok, why = False, f"error: {e}"
        out[f"{kind}:{name}"] = {"available": ok, "reason": why}
    return out


def collect() -> Dict[str, Any]:
    blender = find_blender()
    blender_ver = _run([blender, "--background", "--version"]).splitlines()[0] if blender else None
    report = {
        "os": {"system": platform.system(), "release": platform.release(),
               "version": platform.version(), "machine": platform.machine()},
        "python": {"version": platform.python_version(),
                   "executable": os.sys.executable},
        "gpu": _gpu_info(),
        "cuda": {"nvcc": _which("nvcc"),
                 "nvcc_version": _run(["nvcc", "--version"]) if _which("nvcc") else None},
        "disk": _disk(),
        "tools": {
            "git": _which("git"), "ffmpeg": _which("ffmpeg"),
            "docker": _which("docker"), "conda": _which("conda"),
            "blender": blender, "blender_version": blender_ver,
        },
        "comfyui": _comfyui(),
        "providers": _providers(),
    }
    return report


def run_doctor(write: bool = True) -> Dict[str, Any]:
    report = collect()
    if write:
        out = paths.EVIDENCE_DIR / "environment" / "environment.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def print_summary(report: Dict[str, Any]) -> None:
    g = report["gpu"]
    print("== Environment doctor ==")
    print(f"OS      : {report['os']['system']} {report['os']['release']}")
    print(f"Python  : {report['python']['version']}")
    if g.get("available"):
        for gpu in g.get("gpus", []):
            print(f"GPU     : {gpu['name']}  VRAM {gpu['vram_free_mb']}/{gpu['vram_total_mb']} MB free")
    else:
        print(f"GPU     : none ({g.get('reason')})")
    t = report["tools"]
    print(f"Blender : {t.get('blender_version') or t.get('blender') or 'NOT FOUND'}")
    print(f"ffmpeg  : {t.get('ffmpeg') or 'NOT FOUND'}   git: {bool(t.get('git'))}   docker: {bool(t.get('docker'))}")
    print(f"ComfyUI : {report['comfyui'].get('reachable')}")
    print("Providers available:")
    for k, v in report["providers"].items():
        mark = "OK " if v["available"] else "-- "
        print(f"  {mark}{k}: {v['reason']}")
