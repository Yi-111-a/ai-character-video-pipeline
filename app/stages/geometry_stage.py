"""Geometry stages: gaussian preview, image->mesh, and mesh cleanup.

  * ``run_gaussian``  -> optional TripoSplat-style 3D Gaussian preview. Skipped
    (cleanly, state still advances) when no gaussian provider is available; the
    Gaussian is preview-only and never used as the animatable mesh (SPEC s.2.1).
  * ``run_geometry``  -> the animatable mesh via the geometry provider.
  * ``run_mesh_clean``-> Blender cleanup + QC report (SPEC s.11).
"""
from __future__ import annotations

import json
from pathlib import Path

from ..backends import run_blender
from ..paths import BLENDER_SCRIPTS_DIR
from ..providers.base import ProviderResult, ProviderError, StageContext, get_provider
from ..providers.select import select_provider


def run_gaussian(ctx: StageContext) -> ProviderResult:
    name = ctx.config.get("providers.gaussian", None)
    if name:
        try:
            prov = get_provider("gaussian", name)
            ok, why = prov.available()
            if ok:
                res = prov.run(ctx)
                return res
            ctx.log(f"[gaussian] provider '{name}' unavailable ({why}); skipping preview")
        except KeyError:
            ctx.log(f"[gaussian] provider '{name}' not registered; skipping preview")
    else:
        ctx.log("[gaussian] no gaussian provider configured; skipping optional preview")
    return ProviderResult(
        artifacts={}, metadata={"skipped": True, "reason": "no gaussian provider"},
        provider="gaussian-skip", version="0", synthetic=True,
    )


def run_geometry(ctx: StageContext) -> ProviderResult:
    sel = select_provider(ctx.config, "geometry", "geometry")
    ctx.log(f"[geometry] {sel.reason}")
    res = sel.provider.run(ctx)
    res.metadata = {**res.metadata, "selection": sel.reason, "fallback": sel.used_fallback}
    return res


def run_mesh_clean(ctx: StageContext) -> ProviderResult:
    mesh_raw = ctx.require("mesh_raw")
    out = ctx.workdir / "character_clean.glb"
    report = ctx.workdir / "mesh_qc.json"
    script = BLENDER_SCRIPTS_DIR / "clean_mesh.py"
    rc, _ = run_blender(
        script,
        ["--input", mesh_raw, "--output", str(out), "--report", str(report),
         "--target-faces", str(ctx.config.get("mesh.target_faces", 50000)),
         "--height-m", str(ctx.config.get("mesh.target_height_m", 1.7))],
        log=ctx.log,
    )
    if rc != 0 or not out.exists():
        raise ProviderError(f"mesh cleanup failed (rc={rc}); see log and {report}")
    qc = {}
    if report.exists():
        qc = json.loads(report.read_text(encoding="utf-8"))
    if not qc.get("riggable", True):
        ctx.log(f"[mesh_clean] WARNING: QC reports mesh may not be riggable: {qc.get('warnings')}")
    return ProviderResult(
        artifacts={"mesh_clean": str(out), "mesh_qc": str(report)},
        metadata=qc, provider="blender-clean", version="1.0",
        synthetic=False,
    )
