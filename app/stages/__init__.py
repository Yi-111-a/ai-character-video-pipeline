"""Pipeline stage registry.

Each stage advances the job to a target :class:`JobState`. Stages are plain
functions ``run(ctx: StageContext) -> ProviderResult``; the engine wires inputs,
caching, logging and persistence around them. Stages marked ``blockable=True``
may stop the run cleanly (not FAIL) when their provider is unavailable on this
host -- e.g. ``ai_render`` is blockable so a laptop still completes the
white-model milestone and resumes the AI repaint later on a GPU host.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List

from ..state import JobState
from ..providers.base import ProviderResult, StageContext

from .input_stage import run as run_input
from .geometry_stage import run_gaussian, run_geometry, run_mesh_clean
from .rigging_stage import run_rigging, run_motion
from .render_stage import run_retarget, run_reference_render, run_ai_render, run_export


@dataclass
class Stage:
    name: str
    to_state: JobState
    run: Callable[[StageContext], ProviderResult]
    blockable: bool = False


STAGES: List[Stage] = [
    Stage("input",            JobState.IMAGE_READY,            run_input),
    Stage("gaussian",         JobState.GAUSSIAN_READY,         run_gaussian, blockable=True),
    Stage("geometry",         JobState.MESH_READY,             run_geometry),
    Stage("mesh_clean",       JobState.MESH_CLEANED,           run_mesh_clean),
    Stage("rigging",          JobState.RIGGED,                 run_rigging),
    Stage("motion",           JobState.MOTION_READY,           run_motion),
    Stage("retarget",         JobState.RETARGETED,             run_retarget),
    Stage("reference_render", JobState.REFERENCE_VIDEO_READY,  run_reference_render),
    Stage("ai_render",        JobState.AI_RENDER_READY,        run_ai_render, blockable=True),
    Stage("export",           JobState.EXPORTED,               run_export),
]

STAGE_BY_NAME = {s.name: s for s in STAGES}


def stages_from(stage_name: str) -> List[Stage]:
    names = [s.name for s in STAGES]
    if stage_name not in names:
        raise KeyError(f"unknown stage '{stage_name}'. Known: {names}")
    return STAGES[names.index(stage_name):]
