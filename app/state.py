"""Job state machine.

A job moves through an ordered set of states (SPEC.md section 8). Each pipeline
stage advances the job from one state to the next. The state is persisted to
``runs/<job_id>/job.json`` after every stage so the pipeline can resume from the
last successful state after a crash or interruption.
"""
from __future__ import annotations

from enum import Enum
from typing import List, Optional


class JobState(str, Enum):
    CREATED = "CREATED"
    IMAGE_READY = "IMAGE_READY"
    GAUSSIAN_READY = "GAUSSIAN_READY"
    MESH_READY = "MESH_READY"
    MESH_CLEANED = "MESH_CLEANED"
    RIGGED = "RIGGED"
    MOTION_READY = "MOTION_READY"
    RETARGETED = "RETARGETED"
    REFERENCE_VIDEO_READY = "REFERENCE_VIDEO_READY"
    AI_RENDER_READY = "AI_RENDER_READY"
    EXPORTED = "EXPORTED"
    FAILED = "FAILED"


# The canonical "happy path" order of states. FAILED is terminal-but-recoverable
# and is intentionally excluded from the linear order.
STATE_ORDER: List[JobState] = [
    JobState.CREATED,
    JobState.IMAGE_READY,
    JobState.GAUSSIAN_READY,
    JobState.MESH_READY,
    JobState.MESH_CLEANED,
    JobState.RIGGED,
    JobState.MOTION_READY,
    JobState.RETARGETED,
    JobState.REFERENCE_VIDEO_READY,
    JobState.AI_RENDER_READY,
    JobState.EXPORTED,
]


def state_index(state: JobState) -> int:
    """Position of *state* in the happy-path order (FAILED -> -1)."""
    try:
        return STATE_ORDER.index(state)
    except ValueError:
        return -1


def is_at_least(current: JobState, target: JobState) -> bool:
    """True if *current* has reached or passed *target* on the happy path."""
    return state_index(current) >= state_index(target) >= 0


def next_state(state: JobState) -> Optional[JobState]:
    """The state that follows *state*, or None if already EXPORTED/terminal."""
    idx = state_index(state)
    if idx < 0 or idx + 1 >= len(STATE_ORDER):
        return None
    return STATE_ORDER[idx + 1]
