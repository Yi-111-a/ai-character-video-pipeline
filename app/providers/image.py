"""Image input providers: text->image generation backends.

Two interchangeable implementations behind the same interface (SPEC.md s.9):
  * ``comfyui_image``  -> a local ComfyUI text-to-image workflow,
  * ``http_api``       -> a generic HTTP image API (URL + key from config/env).

Image *upload* does not need a provider; the input stage handles it directly.
"""
from __future__ import annotations

import base64
import os
from pathlib import Path

from .base import Provider, ProviderResult, ProviderUnavailable, StageContext, register_provider

DEFAULT_POSITIVE = (
    "single character, full body, front view, natural A-pose, legs apart, "
    "hands separated from body, clear fingers, no occluding objects, "
    "plain or transparent background, character centered"
)


@register_provider
class HttpApiImageProvider(Provider):
    kind = "image"
    name = "http_api"

    def version(self) -> str:
        return "http-image-1.0"

    def available(self):
        url = os.environ.get("IMAGE_API_URL")
        return bool(url), "set IMAGE_API_URL (+ IMAGE_API_KEY) to enable"

    def run(self, ctx: StageContext) -> ProviderResult:
        import requests  # lazy
        url = os.environ.get("IMAGE_API_URL")
        if not url:
            raise ProviderUnavailable(
                "IMAGE_API_URL not set. Configure a text-to-image HTTP endpoint or "
                "use input.mode=upload / providers.image=comfyui_image.")
        key = os.environ.get("IMAGE_API_KEY", "")
        body = {
            "prompt": ctx.config.get("input.prompt", "") + ", " + DEFAULT_POSITIVE,
            "negative_prompt": ctx.config.get("input.negative_prompt", ""),
            "seed": int(ctx.config.get("input.seed", 0) or 0),
            "width": int(ctx.config.get("input.width", 768)),
            "height": int(ctx.config.get("input.height", 1024)),
        }
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        r = requests.post(url, json=body, headers=headers, timeout=120)
        r.raise_for_status()
        out = ctx.workdir / "generated.png"
        ct = r.headers.get("content-type", "")
        if "application/json" in ct:
            data = r.json()
            b64 = data.get("image") or (data.get("images") or [None])[0]
            if not b64:
                raise ProviderUnavailable("Image API JSON had no 'image'/'images' field.")
            out.write_bytes(base64.b64decode(b64.split(",")[-1]))
        else:
            out.write_bytes(r.content)
        ctx.log(f"[image.http_api] saved {out.name} ({out.stat().st_size} bytes)")
        return ProviderResult(
            artifacts={"input_image": str(out)},
            metadata={"prompt": body["prompt"], "endpoint": url},
            provider=self.name, version=self.version(), synthetic=False,
        )


@register_provider
class ComfyUIImageProvider(Provider):
    kind = "image"
    name = "comfyui_image"

    def version(self) -> str:
        return "comfyui-image-1.0"

    def available(self):
        from .comfyui import ComfyUIClient
        url = "http://127.0.0.1:8188"
        return ComfyUIClient(url).health(), f"ComfyUI server @ {url}"

    def run(self, ctx: StageContext) -> ProviderResult:
        import json
        from .comfyui import ComfyUIClient
        from ..workflow_params import substitute_workflow_params
        url = ctx.config.get("comfyui.url", "http://127.0.0.1:8188")
        client = ComfyUIClient(url)
        if not client.health():
            raise ProviderUnavailable(f"ComfyUI not reachable at {url}.")
        wf_path = ctx.config.get("comfyui.image_workflow_path") or str(
            Path(__file__).resolve().parents[2] / "workflows" / "comfyui" / "txt2img.json")
        if not Path(wf_path).exists():
            raise ProviderUnavailable(f"image workflow not found: {wf_path}")
        wf = json.loads(Path(wf_path).read_text(encoding="utf-8"))
        wf = substitute_workflow_params(wf, {
            "prompt": ctx.config.get("input.prompt", "") + ", " + DEFAULT_POSITIVE,
            "negative_prompt": ctx.config.get("input.negative_prompt", ""),
            "seed": int(ctx.config.get("input.seed", 0) or 0),
            "width": int(ctx.config.get("input.width", 768)),
            "height": int(ctx.config.get("input.height", 1024)),
            "output_dir": str(ctx.workdir),
        })
        pid = client.submit(wf)
        hist = client.wait(pid)
        imgs = client.collect_videos(hist, ctx.workdir)  # also collects 'images'
        if not imgs:
            raise ProviderUnavailable("ComfyUI image workflow produced no image.")
        return ProviderResult(
            artifacts={"input_image": imgs[0]},
            metadata={"prompt_id": pid},
            provider=self.name, version=self.version(), synthetic=False,
        )
