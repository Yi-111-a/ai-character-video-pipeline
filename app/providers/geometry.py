"""Image->3D geometry providers.

Two real, GPU-backed implementations behind the geometry interface (SPEC.md s.10):
  * ``triposr``    -> fast single-image -> mesh (TripoSR), good on 8-16 GB.
  * ``hunyuan3d``  -> Hunyuan3D-2 (mini/shape modes for low VRAM) -> GLB mesh.

Both import torch lazily and gate on model presence, so this module imports
cheaply on a laptop. They run for real on a GPU box (e.g. Colab); locally they
report unavailable and the engine falls back to the synthetic provider if
``orchestrator.allow_synthetic_fallback`` is set.
"""
from __future__ import annotations

from pathlib import Path

from .base import Provider, ProviderResult, ProviderUnavailable, StageContext, register_provider


def _torch_cuda():
    try:
        import torch  # lazy
        return torch.cuda.is_available()
    except Exception:
        return False


@register_provider
class TripoSRProvider(Provider):
    kind = "geometry"
    name = "triposr"

    def version(self) -> str:
        return "triposr-1.0"

    def available(self):
        if not _torch_cuda():
            return False, "CUDA torch not available"
        try:
            import tsr  # noqa: F401  (the TripoSR package)
            return True, "ok"
        except Exception:
            return False, "TripoSR package not installed (pip install -r requirements-colab.txt)"

    def run(self, ctx: StageContext) -> ProviderResult:
        ok, why = self.available()
        if not ok:
            raise ProviderUnavailable(f"triposr unavailable: {why}")
        import torch
        from tsr.system import TSR
        from tsr.utils import remove_background, resize_foreground
        from PIL import Image

        img_path = ctx.require("image_normalized")
        model = TSR.from_pretrained(
            ctx.config.get("models.triposr.repo", "stabilityai/TripoSR"),
            config_name="config.yaml", weight_name="model.ckpt",
        )
        model.renderer.set_chunk_size(8192)
        model.to("cuda")
        image = Image.open(img_path).convert("RGB")
        image = resize_foreground(remove_background(image), 0.85)
        with torch.no_grad():
            scene_codes = model([image], device="cuda")
        meshes = model.extract_mesh(scene_codes, resolution=int(ctx.config.get("geometry.mc_resolution", 256)))
        out = ctx.workdir / "character_raw.glb"
        meshes[0].export(str(out))
        ctx.log(f"[geometry.triposr] exported {out.name}")
        return ProviderResult(
            artifacts={"mesh_raw": str(out)},
            metadata={"resolution": int(ctx.config.get("geometry.mc_resolution", 256))},
            provider=self.name, version=self.version(), synthetic=False,
        )


@register_provider
class Hunyuan3DProvider(Provider):
    kind = "geometry"
    name = "hunyuan3d"

    def version(self) -> str:
        return "hunyuan3d-2-1.0"

    def available(self):
        if not _torch_cuda():
            return False, "CUDA torch not available"
        try:
            import hy3dgen  # noqa: F401
            return True, "ok"
        except Exception:
            return False, "hy3dgen (Hunyuan3D-2) not installed; see requirements-colab.txt"

    def run(self, ctx: StageContext) -> ProviderResult:
        ok, why = self.available()
        if not ok:
            raise ProviderUnavailable(f"hunyuan3d unavailable: {why}")
        import torch
        from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
        from hy3dgen.rembg import BackgroundRemover
        from PIL import Image

        repo = ctx.config.get("models.hunyuan3d.repo", "tencent/Hunyuan3D-2mini")
        low_vram = bool(ctx.config.get("geometry.low_vram", True))
        img = Image.open(ctx.require("image_normalized")).convert("RGB")
        img = BackgroundRemover()(img)
        pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(repo)
        if low_vram and hasattr(pipe, "enable_flashvdm"):
            pipe.enable_flashvdm()
        mesh = pipe(
            image=img,
            num_inference_steps=int(ctx.config.get("geometry.steps", 30)),
            octree_resolution=int(ctx.config.get("geometry.octree_resolution", 256)),
            generator=torch.manual_seed(int(ctx.config.get("geometry.seed", 1234))),
        )[0]
        out = ctx.workdir / "character_raw.glb"
        mesh.export(str(out))
        ctx.log(f"[geometry.hunyuan3d] exported {out.name} (repo={repo}, low_vram={low_vram})")
        return ProviderResult(
            artifacts={"mesh_raw": str(out)},
            metadata={"repo": repo, "low_vram": low_vram,
                      "shape_only": True},
            provider=self.name, version=self.version(), synthetic=False,
        )
