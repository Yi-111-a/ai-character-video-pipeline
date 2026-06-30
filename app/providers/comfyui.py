"""ComfyUI client + video-to-video AI repaint provider.

The client (`ComfyUIClient`) is a real, dependency-light HTTP/WebSocket client
that talks to a running ComfyUI server (local or a Colab tunnel). The provider
(`ComfyUIVideoProvider`) loads a workflow JSON template, substitutes the dynamic
parameters required by SPEC.md section 16, submits it, waits for completion and
collects the output video.

It deliberately does NOT bundle model weights; the workflow references models by
name and ComfyUI resolves them from its own model directory.
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from .base import Provider, ProviderResult, ProviderUnavailable, StageContext, register_provider
from ..workflow_params import substitute_workflow_params


class ComfyUIClient:
    """Minimal real ComfyUI API client (REST /prompt + /history polling)."""

    def __init__(self, base_url: str = "http://127.0.0.1:8188", timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.client_id = uuid.uuid4().hex

    def _requests(self):
        try:
            import requests  # lazy
        except ImportError as e:  # pragma: no cover
            raise ProviderUnavailable("`requests` not installed (pip install requests)") from e
        return requests

    def health(self) -> bool:
        requests = self._requests()
        try:
            r = requests.get(f"{self.base_url}/system_stats", timeout=self.timeout)
            return r.status_code == 200
        except Exception:
            return False

    def object_info(self) -> Dict[str, Any]:
        requests = self._requests()
        r = requests.get(f"{self.base_url}/object_info", timeout=self.timeout)
        r.raise_for_status()
        return r.json()

    def missing_nodes(self, workflow: Dict[str, Any]) -> list[str]:
        """Class types referenced by the workflow that the server doesn't know."""
        try:
            known = set(self.object_info().keys())
        except Exception:
            return []
        used = {n.get("class_type") for n in workflow.values() if isinstance(n, dict)}
        return sorted(t for t in used if t and t not in known)

    def submit(self, workflow: Dict[str, Any]) -> str:
        requests = self._requests()
        payload = {"prompt": workflow, "client_id": self.client_id}
        r = requests.post(f"{self.base_url}/prompt", json=payload, timeout=self.timeout)
        r.raise_for_status()
        return r.json()["prompt_id"]

    def wait(self, prompt_id: str, poll_s: float = 2.0, max_wait_s: float = 3600.0) -> Dict[str, Any]:
        requests = self._requests()
        waited = 0.0
        while waited <= max_wait_s:
            r = requests.get(f"{self.base_url}/history/{prompt_id}", timeout=self.timeout)
            if r.status_code == 200:
                hist = r.json()
                if prompt_id in hist:
                    return hist[prompt_id]
            time.sleep(poll_s)
            waited += poll_s
        raise TimeoutError(f"ComfyUI prompt {prompt_id} did not finish in {max_wait_s}s")

    def collect_videos(self, history: Dict[str, Any], out_dir: Path) -> list[str]:
        """Download produced video/gif/image outputs to *out_dir*."""
        requests = self._requests()
        out_dir.mkdir(parents=True, exist_ok=True)
        saved: list[str] = []
        outputs = history.get("outputs", {})
        for node_out in outputs.values():
            for key in ("gifs", "videos", "images"):
                for item in node_out.get(key, []) or []:
                    params = {k: item[k] for k in ("filename", "subfolder", "type") if k in item}
                    r = requests.get(f"{self.base_url}/view", params=params, timeout=60)
                    if r.status_code == 200 and r.content:
                        dst = out_dir / item["filename"]
                        dst.write_bytes(r.content)
                        saved.append(str(dst))
        return saved


@register_provider
class ComfyUIVideoProvider(Provider):
    kind = "comfyui"
    name = "local_control_video"

    def version(self) -> str:
        return "comfyui-client-1.0"

    def _server_url(self, ctx: StageContext) -> str:
        return ctx.config.get("comfyui.url", "http://127.0.0.1:8188")

    def available(self):
        url = "http://127.0.0.1:8188"
        return ComfyUIClient(url).health(), f"ComfyUI server @ {url}"

    def run(self, ctx: StageContext) -> ProviderResult:
        url = self._server_url(ctx)
        client = ComfyUIClient(url)
        if not client.health():
            raise ProviderUnavailable(
                f"ComfyUI not reachable at {url}. Start ComfyUI (or set comfyui.url "
                f"to a Colab tunnel) before running the ai_render stage."
            )
        wf_name = ctx.config.get("comfyui.workflow", "local_control_video")
        wf_path = ctx.config.get("comfyui.workflow_path") or \
            str((Path(__file__).resolve().parents[2] / "workflows" / "comfyui" / f"{wf_name}.json"))
        workflow = json.loads(Path(wf_path).read_text(encoding="utf-8"))

        params = {
            "reference_video": ctx.require("reference_rgb_mp4"),
            "character_image": ctx.artifact("image_normalized") or ctx.artifact("input_image") or "",
            "depth_video": ctx.artifact("reference_depth_mp4") or "",
            "openpose_video": ctx.artifact("reference_openpose_mp4") or "",
            "mask_video": ctx.artifact("reference_mask_mp4") or "",
            "prompt": ctx.config.get("render.prompt", ""),
            "negative_prompt": ctx.config.get("render.negative_prompt", ""),
            "seed": int(ctx.config.get("render.seed", ctx.config.get("motion.seed", 0)) or 0),
            "width": int(ctx.config.get("render.width", 768)),
            "height": int(ctx.config.get("render.height", 432)),
            "output_dir": str(ctx.workdir),
        }
        workflow = substitute_workflow_params(workflow, params)

        missing = client.missing_nodes(workflow)
        if missing:
            raise ProviderUnavailable(
                "ComfyUI is missing required custom nodes: " + ", ".join(missing) +
                ". Install them via ComfyUI-Manager and restart, then re-run.")

        ctx.log(f"[comfyui] submitting workflow '{wf_name}' to {url}")
        prompt_id = client.submit(workflow)
        history = client.wait(prompt_id, max_wait_s=float(ctx.config.get("comfyui.max_wait_s", 3600)))
        videos = client.collect_videos(history, ctx.workdir)
        if not videos:
            raise ProviderUnavailable("ComfyUI finished but produced no video output.")
        return ProviderResult(
            artifacts={"ai_video_mp4": videos[0]},
            metadata={"prompt_id": prompt_id, "outputs": videos, "workflow": wf_name},
            provider=self.name, version=self.version(), synthetic=False,
        )
