from app.workflow_params import (
    substitute_workflow_params, find_placeholders, missing_keys,
)


WF = {
    "1": {"class_type": "LoadVideo", "inputs": {"video": "{{reference_video}}"}},
    "5": {"class_type": "KSampler", "inputs": {"seed": "{{seed}}", "steps": 20}},
    "3": {"class_type": "CLIPTextEncode", "inputs": {"text": "a {{prompt}} scene"}},
}


def test_full_string_keeps_type():
    out = substitute_workflow_params(WF, {"reference_video": "/a.mp4", "seed": 42,
                                          "prompt": "robot"})
    assert out["1"]["inputs"]["video"] == "/a.mp4"
    assert out["5"]["inputs"]["seed"] == 42          # int preserved, not "42"
    assert out["3"]["inputs"]["text"] == "a robot scene"


def test_unknown_placeholder_left_untouched():
    out = substitute_workflow_params(WF, {"seed": 1})
    assert out["1"]["inputs"]["video"] == "{{reference_video}}"


def test_find_and_missing():
    assert find_placeholders(WF) == ["prompt", "reference_video", "seed"]
    assert missing_keys(WF, {"seed": 1}) == ["prompt", "reference_video"]
    assert missing_keys(WF, {"seed": 1, "prompt": "x", "reference_video": "y"}) == []


def test_original_not_mutated():
    substitute_workflow_params(WF, {"seed": 9})
    assert WF["5"]["inputs"]["seed"] == "{{seed}}"
