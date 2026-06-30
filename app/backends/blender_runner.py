"""Headless Blender driver.

Locates a Blender executable and runs a Python script inside it with
``blender --background --python <script> -- <args>``. Blender's own ``--`` marker
separates Blender args from script args, which our scripts parse with argparse.

Resolution order for the executable:
  1. ``$BLENDER`` environment variable
  2. ``blender`` on PATH
  3. a set of common Windows/Linux install locations (incl. the portable build
     this project was developed against).
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Callable, List, Optional, Sequence, Tuple

_COMMON_PATHS = [
    r"C:\tmp\blender-4.5.10-portable\blender-4.5.10-windows-x64\blender.exe",
    r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe",
    r"C:\Program Files\Blender Foundation\Blender 4.4\blender.exe",
    r"C:\Program Files\Blender Foundation\Blender 4.3\blender.exe",
    "/usr/bin/blender",
    "/usr/local/bin/blender",
    "/snap/bin/blender",
    "/opt/blender/blender",
]


def find_blender() -> Optional[str]:
    env = os.environ.get("BLENDER")
    if env and Path(env).exists():
        return env
    onpath = shutil.which("blender")
    if onpath:
        return onpath
    for p in _COMMON_PATHS:
        if Path(p).exists():
            return p
    return None


def run_blender(
    script: str | Path,
    args: Sequence[str] = (),
    log: Callable[[str], None] = print,
    blender: Optional[str] = None,
    timeout: float = 1800.0,
    cwd: Optional[str] = None,
) -> Tuple[int, str]:
    """Run *script* in headless Blender. Returns (returncode, combined_output)."""
    exe = blender or find_blender()
    if not exe:
        raise FileNotFoundError(
            "Blender executable not found. Set $BLENDER or install Blender "
            "(see scripts/install.ps1 / install.sh).")
    cmd: List[str] = [exe, "--background", "--factory-startup",
                      "--python", str(script), "--"] + [str(a) for a in args]
    log(f"[blender] {' '.join(cmd)}")
    proc = subprocess.run(
        cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd,
        encoding="utf-8", errors="replace",
    )
    out = (proc.stdout or "") + ("\n[stderr]\n" + proc.stderr if proc.stderr else "")
    log(out[-4000:])
    return proc.returncode, out
