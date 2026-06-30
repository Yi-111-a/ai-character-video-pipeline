"""FFmpeg helpers: locate binaries, probe, segment-plan and concat (SPEC s.16).

ffmpeg/ffprobe are resolved from ``$FFMPEG``/``$FFPROBE``, then PATH, then the
repo-local ``tools/`` directory (where scripts/install fetches a static build).
Long videos are split into overlapping segments so a video model with a max
frame count can process them consistently, then concatenated.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .paths import REPO_ROOT


def _find(name: str, env: str) -> Optional[str]:
    p = os.environ.get(env)
    if p and Path(p).exists():
        return p
    onpath = shutil.which(name)
    if onpath:
        return onpath
    for cand in (REPO_ROOT / "tools" / f"{name}.exe", REPO_ROOT / "tools" / name):
        if cand.exists():
            return str(cand)
    return None


def find_ffmpeg() -> Optional[str]:
    return _find("ffmpeg", "FFMPEG")


def find_ffprobe() -> Optional[str]:
    return _find("ffprobe", "FFPROBE")


def probe_video(path: str) -> Dict[str, object]:
    exe = find_ffprobe()
    if not exe:
        return {"probed": False, "reason": "ffprobe not found"}
    try:
        import json
        out = subprocess.run(
            [exe, "-v", "error", "-select_streams", "v:0",
             "-count_frames", "-show_entries",
             "stream=nb_read_frames,width,height,duration,avg_frame_rate",
             "-of", "json", path], capture_output=True, text=True, timeout=120)
        data = json.loads(out.stdout or "{}")
        s = (data.get("streams") or [{}])[0]
        return {"probed": True, **s}
    except Exception as e:
        return {"probed": False, "reason": str(e)}


def segment_plan(total_frames: int, max_frames: int, overlap: int) -> List[Tuple[int, int]]:
    """Split ``[0, total_frames)`` into windows of <= max_frames with *overlap*
    shared frames between consecutive windows. Returns inclusive-exclusive ranges.
    """
    if total_frames <= 0:
        return []
    if max_frames <= 0 or total_frames <= max_frames:
        return [(0, total_frames)]
    if overlap < 0 or overlap >= max_frames:
        raise ValueError("overlap must be in [0, max_frames)")
    step = max_frames - overlap
    out: List[Tuple[int, int]] = []
    start = 0
    while start < total_frames:
        end = min(start + max_frames, total_frames)
        out.append((start, end))
        if end >= total_frames:
            break
        start += step
    return out


def concat_videos(paths: List[str], out_path: str) -> str:
    """Concatenate MP4 segments with the ffmpeg concat demuxer (stream copy)."""
    exe = find_ffmpeg()
    if not exe:
        raise RuntimeError("ffmpeg not found (set $FFMPEG or run scripts/install).")
    listfile = Path(out_path).with_suffix(".concat.txt")
    listfile.write_text("".join(f"file '{Path(p).as_posix()}'\n" for p in paths),
                        encoding="utf-8")
    subprocess.run([exe, "-y", "-f", "concat", "-safe", "0", "-i", str(listfile),
                    "-c", "copy", out_path], check=True, capture_output=True, text=True)
    listfile.unlink(missing_ok=True)
    return out_path
