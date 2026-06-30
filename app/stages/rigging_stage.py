"""Rigging + motion stages (SPEC.md s.12, s.13).

  * ``run_rigging`` -> auto-rig provider yields a skeleton (+ optionally a skinned
    mesh). Uniform output: at minimum ``skeleton_json`` used by the Blender
    retarget step; real providers may also emit ``rig_fbx``/``rig_glb``.
  * ``run_motion``  -> text->motion provider yields ``motion_json`` (per-frame
    rotations + root translation) consumed by retargeting.
"""
from __future__ import annotations

from ..providers.base import ProviderResult, StageContext
from ..providers.select import select_provider


def run_rigging(ctx: StageContext) -> ProviderResult:
    sel = select_provider(ctx.config, "rigging", "rigging")
    ctx.log(f"[rigging] {sel.reason}")
    res = sel.provider.run(ctx)
    res.metadata = {**res.metadata, "selection": sel.reason, "fallback": sel.used_fallback}
    return res


def run_motion(ctx: StageContext) -> ProviderResult:
    sel = select_provider(ctx.config, "motion", "motion")
    ctx.log(f"[motion] {sel.reason}")
    res = sel.provider.run(ctx)
    res.metadata = {**res.metadata, "selection": sel.reason, "fallback": sel.used_fallback}
    return res
