"""Auto-rigging providers (SPEC.md s.2.2, s.12).

Priority order for humanoids: MIA -> UniRig -> (other) -> AccuRIG adapter.
All implement the same ``RiggingProvider`` contract: take a clean mesh, produce
a skeleton + skinned mesh, and emit a uniform output regardless of the tool.

Real providers import their heavy deps lazily and gate on model presence; the
clearly-labelled synthetic rig provider lives in :mod:`app.providers.synthetic`.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .base import Provider, ProviderResult, ProviderUnavailable, StageContext, register_provider


@register_provider
class UniRigProvider(Provider):
    kind = "rigging"
    name = "unirig"

    def version(self) -> str:
        return "unirig-1.0"

    def available(self):
        try:
            import torch
            if not torch.cuda.is_available():
                return False, "CUDA torch not available"
        except Exception:
            return False, "torch not available"
        repo = Path(__file__).resolve().parents[2] / "models" / "UniRig"
        if not repo.exists():
            return False, f"UniRig repo/weights not found at {repo}"
        return True, "ok"

    def run(self, ctx: StageContext) -> ProviderResult:
        ok, why = self.available()
        if not ok:
            raise ProviderUnavailable(f"unirig unavailable: {why}")
        mesh = ctx.require("mesh_clean")
        out = ctx.workdir / "character_rigged.fbx"
        repo = Path(__file__).resolve().parents[2] / "models" / "UniRig"
        # UniRig ships a CLI; invoke it for skeleton + skin prediction.
        cmd = ["python", str(repo / "run.py"),
               "--input", mesh, "--output", str(out),
               "--mode", ctx.config.get("rigging.character_type", "humanoid")]
        ctx.log("[rigging.unirig] " + " ".join(cmd))
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(repo))
        ctx.log(proc.stdout[-2000:])
        if proc.returncode != 0:
            raise ProviderUnavailable(f"UniRig failed: {proc.stderr[-800:]}")
        skel = ctx.workdir / "skeleton.json"  # UniRig export step writes this
        return ProviderResult(
            artifacts={"rig_fbx": str(out), "skeleton_json": str(skel)},
            metadata={"tool": "unirig"},
            provider=self.name, version=self.version(), synthetic=False,
        )


@register_provider
class AccuRigProvider(Provider):
    kind = "rigging"
    name = "accurig"

    def version(self) -> str:
        return "accurig-adapter-1.0"

    def available(self):
        exe = shutil.which("AccuRIG") or shutil.which("accurig")
        return bool(exe), "AccuRIG is a GUI tool; only the import adapter is automatable"

    def run(self, ctx: StageContext) -> ProviderResult:
        # AccuRIG is GUI-driven and therefore cannot be the default automated path
        # (SPEC.md s.2.2). The adapter only *imports* an already-rigged FBX a user
        # produced with AccuRIG, when configured to do so.
        rigged = ctx.config.get("rigging.accurig_fbx")
        if not rigged or not Path(rigged).exists():
            raise ProviderUnavailable(
                "AccuRIG is an optional GUI provider. Set rigging.accurig_fbx to a "
                "rigged FBX exported from AccuRIG, or use providers.rigging=unirig.")
        out = ctx.workdir / "character_rigged.fbx"
        shutil.copy(rigged, out)
        return ProviderResult(
            artifacts={"rig_fbx": str(out)},
            metadata={"tool": "accurig", "source": rigged},
            provider=self.name, version=self.version(), synthetic=False,
        )
