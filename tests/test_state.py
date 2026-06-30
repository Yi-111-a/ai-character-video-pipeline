from app.state import JobState, STATE_ORDER, next_state, is_at_least, state_index


def test_state_order_is_linear_and_complete():
    assert STATE_ORDER[0] == JobState.CREATED
    assert STATE_ORDER[-1] == JobState.EXPORTED
    assert JobState.FAILED not in STATE_ORDER
    # strictly increasing indices
    idx = [state_index(s) for s in STATE_ORDER]
    assert idx == sorted(idx) == list(range(len(STATE_ORDER)))


def test_next_state():
    assert next_state(JobState.CREATED) == JobState.IMAGE_READY
    assert next_state(JobState.REFERENCE_VIDEO_READY) == JobState.AI_RENDER_READY
    assert next_state(JobState.EXPORTED) is None
    assert next_state(JobState.FAILED) is None


def test_is_at_least():
    assert is_at_least(JobState.MESH_CLEANED, JobState.IMAGE_READY)
    assert is_at_least(JobState.IMAGE_READY, JobState.IMAGE_READY)
    assert not is_at_least(JobState.IMAGE_READY, JobState.RIGGED)
    assert not is_at_least(JobState.FAILED, JobState.CREATED)
