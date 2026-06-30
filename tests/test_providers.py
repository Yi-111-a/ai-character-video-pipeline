import os

from app.config import Config
from app.providers.base import StageContext, list_providers, get_provider
from app.providers.select import select_provider
import app.providers  # noqa: F401  (populate registry)


def make_ctx(tmp_path, cfg=None):
    return StageContext(job_id="t", stage="s", config=Config(data=cfg or {}),
                        artifacts={}, workdir=tmp_path, models_dir=tmp_path,
                        log=lambda m: None)


def test_registry_has_core_providers():
    reg = list_providers()
    for key in [("geometry", "synthetic"), ("rigging", "synthetic"),
                ("motion", "synthetic"), ("geometry", "hunyuan3d"),
                ("rigging", "unirig"), ("comfyui", "local_control_video")]:
        assert key in reg, f"missing provider {key}"


def test_select_falls_back_to_synthetic_when_unavailable():
    cfg = Config(data={"providers": {"geometry": "hunyuan3d"},
                       "orchestrator": {"allow_synthetic_fallback": True}})
    sel = select_provider(cfg, "geometry", "geometry")
    # hunyuan3d is unavailable in CI (no CUDA) -> synthetic fallback
    assert sel.provider.name == "synthetic"
    assert sel.used_fallback is True


def test_select_respects_disabled_fallback():
    cfg = Config(data={"providers": {"geometry": "hunyuan3d"},
                       "orchestrator": {"allow_synthetic_fallback": False}})
    sel = select_provider(cfg, "geometry", "geometry")
    assert sel.provider.name == "hunyuan3d"   # no fallback; will raise on run()
    assert sel.used_fallback is False


def test_synthetic_geometry_writes_valid_obj(tmp_path):
    res = get_provider("geometry", "synthetic").run(make_ctx(tmp_path))
    assert res.synthetic
    path = res.artifacts["mesh_raw"]
    assert os.path.exists(path)
    text = open(path, encoding="utf-8").read()
    assert text.count("\nv ") > 50 and text.count("\nf ") > 50
    assert res.metadata["vertex_count"] > 50


def test_synthetic_motion_frame_count(tmp_path):
    cfg = {"motion": {"duration_seconds": 2, "fps": 24}}
    res = get_provider("motion", "synthetic").run(make_ctx(tmp_path, cfg))
    assert res.metadata["n_frames"] == 48
    assert res.metadata["has_motion"] is True
    assert os.path.exists(res.artifacts["motion_json"])
