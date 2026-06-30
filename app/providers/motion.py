"""Text->motion providers (SPEC.md s.13).

The real provider drives a configurable text-to-motion engine via CLI/Python so
the concrete model (e.g. a MoMask/MDM-family model or the project's chosen
"Kimodo" build) can be selected on the GPU host after on-host verification --
see DECISIONS.md. It outputs a motion file plus candidate scores; the synthetic
provider (app.providers.synthetic) is the clearly-labelled fallback.

Output schema is uniform regardless of engine:
  motion_json : per-frame per-joint rotations + root translation (retarget input)
  motion_npz  : numpy archive (parity with real-model exports)
"""
from __future__ import annotations

import json
import shlex
import subprocess
from pathlib import Path

from .base import Provider, ProviderResult, ProviderUnavailable, StageContext, register_provider


@register_provider
class Text2MotionProvider(Provider):
    kind = "motion"
    name = "text2motion"

    def version(self) -> str:
        return "text2motion-cli-1.0"

    def available(self):
        # The engine is provided as a command template in config; on a fresh host
        # it is not configured, so report unavailable with guidance.
        return False, ("set motion.engine_cmd to your text-to-motion CLI "
                       "(configured on the GPU host; see DECISIONS.md)")

    def run(self, ctx: StageContext) -> ProviderResult:
        cmd_tmpl = ctx.config.get("motion.engine_cmd")
        if not cmd_tmpl:
            raise ProviderUnavailable(
                "motion.engine_cmd not set. Configure the text-to-motion engine on "
                "the GPU host, or use providers.motion=synthetic for the proxy walk.")
        m = ctx.config.section("motion")
        out_json = ctx.workdir / "motion_selected.json"
        cmd = cmd_tmpl.format(
            prompt=shlex.quote(str(m.get("prompt", ""))),
            duration=m.get("duration_seconds", 4),
            fps=m.get("fps", 24),
            seed=m.get("seed", 1234),
            num_samples=m.get("num_samples", 4),
            out=str(out_json),
            workdir=str(ctx.workdir),
        )
        ctx.log(f"[motion.text2motion] {cmd}")
        proc = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        ctx.log(proc.stdout[-2000:])
        if proc.returncode != 0 or not out_json.exists():
            raise ProviderUnavailable(f"text2motion engine failed: {proc.stderr[-800:]}")
        data = json.loads(out_json.read_text(encoding="utf-8"))
        return ProviderResult(
            artifacts={"motion_json": str(out_json)},
            metadata={"n_frames": data.get("n_frames"), "fps": data.get("fps"),
                      "prompt": m.get("prompt", "")},
            provider=self.name, version=self.version(), synthetic=False,
        )
