"""Retarget, white-model render, AI repaint and export stages (SPEC s.14-16).

  * ``run_retarget``         -> Blender builds an armature from the skeleton,
    skins the clean mesh, applies the motion, bakes it -> animated .blend/.glb.
  * ``run_reference_render`` -> Blender renders the white-model reference video
    plus depth/normal/mask passes and camera.json.
  * ``run_ai_render``        -> ComfyUI video-to-video repaint (blockable: a host
    without ComfyUI stops cleanly at the white-model milestone).
  * ``run_export``           -> collect final outputs + write a run report.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from ..backends import run_blender
from ..paths import BLENDER_SCRIPTS_DIR, artifacts_dir
from ..providers.base import ProviderResult, ProviderError, StageContext
from ..providers.select import select_provider


def run_retarget(ctx: StageContext) -> ProviderResult:
    mesh = ctx.require("mesh_clean")
    skeleton = ctx.require("skeleton_json")
    motion = ctx.require("motion_json")
    out_blend = ctx.workdir / "animated_character.blend"
    out_glb = ctx.workdir / "animated_character.glb"
    report = ctx.workdir / "retarget_report.json"
    rc, _ = run_blender(
        BLENDER_SCRIPTS_DIR / "retarget_motion.py",
        ["--mesh", mesh, "--skeleton", skeleton, "--motion", motion,
         "--out-blend", str(out_blend), "--out-glb", str(out_glb),
         "--report", str(report)],
        log=ctx.log,
    )
    if rc != 0 or not out_blend.exists():
        raise ProviderError(f"retarget failed (rc={rc}); see log")
    meta = json.loads(report.read_text(encoding="utf-8")) if report.exists() else {}
    return ProviderResult(
        artifacts={"animated_blend": str(out_blend), "animated_glb": str(out_glb),
                   "retarget_report": str(report)},
        metadata=meta, provider="blender-retarget", version="1.0", synthetic=False,
    )


def run_reference_render(ctx: StageContext) -> ProviderResult:
    scene = ctx.require("animated_blend")
    out_dir = ctx.workdir
    rc, _ = run_blender(
        BLENDER_SCRIPTS_DIR / "render_reference.py",
        ["--scene", scene, "--out-dir", str(out_dir),
         "--width", str(ctx.config.get("render.width", 768)),
         "--height", str(ctx.config.get("render.height", 432)),
         "--fps", str(ctx.config.get("motion.fps", 24)),
         "--camera-prompt", str(ctx.config.get("camera.prompt", "fixed full body shot")),
         "--passes", ctx.config.get("render.passes", "rgb,depth,normal,mask")],
        log=ctx.log,
    )
    rgb = out_dir / "reference_rgb.mp4"
    if rc != 0 or not rgb.exists():
        raise ProviderError(f"reference render failed (rc={rc}); see log")
    arts = {"reference_rgb_mp4": str(rgb)}
    for name, key in (("reference_depth.mp4", "reference_depth_mp4"),
                      ("reference_normal.mp4", "reference_normal_mp4"),
                      ("reference_mask.mp4", "reference_mask_mp4"),
                      ("reference_openpose.mp4", "reference_openpose_mp4"),
                      ("camera.json", "camera_json")):
        p = out_dir / name
        if p.exists():
            arts[key] = str(p)
    return ProviderResult(
        artifacts=arts, metadata={"passes": list(arts.keys())},
        provider="blender-render", version="1.0", synthetic=False,
    )


def run_ai_render(ctx: StageContext) -> ProviderResult:
    sel = select_provider(ctx.config, "comfyui", "ai_render")
    ctx.log(f"[ai_render] {sel.reason}")
    res = sel.provider.run(ctx)
    res.metadata = {**res.metadata, "selection": sel.reason}
    return res


def run_export(ctx: StageContext) -> ProviderResult:
    adir = artifacts_dir(ctx.job_id)
    adir.mkdir(parents=True, exist_ok=True)
    final_src = ctx.artifact("ai_video_mp4") or ctx.artifact("reference_rgb_mp4")
    final_kind = "ai_video" if ctx.artifact("ai_video_mp4") else "reference_only"
    final_dst = adir / "final_video.mp4"
    if final_src and Path(final_src).exists():
        shutil.copy(final_src, final_dst)
    report = {
        "job_id": ctx.job_id,
        "final_kind": final_kind,
        "final_video": str(final_dst) if final_dst.exists() else None,
        "artifacts": dict(ctx.artifacts),
    }
    (adir / "export_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return ProviderResult(
        artifacts={"final_video": str(final_dst)} if final_dst.exists() else {},
        metadata={"final_kind": final_kind},
        provider="export", version="1.0", synthetic=False,
    )
