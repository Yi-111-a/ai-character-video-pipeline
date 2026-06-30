import pytest

from app.media import segment_plan


def test_no_split_when_short():
    assert segment_plan(48, 81, 8) == [(0, 48)]
    assert segment_plan(10, 0, 0) == [(0, 10)]


def test_split_with_overlap():
    # 200 frames, 81 per window, 9 overlap -> step 72
    plan = segment_plan(200, 81, 9)
    assert plan[0] == (0, 81)
    assert plan[1] == (72, 153)
    assert plan[-1][1] == 200
    # consecutive windows overlap by exactly 9
    for (a0, a1), (b0, b1) in zip(plan, plan[1:]):
        assert a1 - b0 == 9


def test_covers_all_frames():
    plan = segment_plan(500, 100, 16)
    covered = set()
    for a, b in plan:
        covered.update(range(a, b))
    assert covered == set(range(500))


def test_bad_overlap():
    with pytest.raises(ValueError):
        segment_plan(100, 20, 20)
