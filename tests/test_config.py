from app.config import Config, deep_merge, load_config


def test_deep_merge_nested():
    base = {"a": {"x": 1, "y": 2}, "b": 3}
    over = {"a": {"y": 20, "z": 30}, "c": 4}
    out = deep_merge(base, over)
    assert out == {"a": {"x": 1, "y": 20, "z": 30}, "b": 3, "c": 4}
    # base untouched
    assert base == {"a": {"x": 1, "y": 2}, "b": 3}


def test_config_dotted_access():
    cfg = Config(data={"render": {"width": 768}, "providers": {"geometry": "hunyuan3d"}})
    assert cfg.get("render.width") == 768
    assert cfg.get("render.height", 432) == 432
    assert cfg.provider_for("geometry") == "hunyuan3d"
    assert cfg.provider_for("missing") == "synthetic"


def test_load_default_config():
    cfg = load_config()
    assert cfg.get("orchestrator.allow_synthetic_fallback") is True
    assert cfg.get("motion.fps") == 24


def test_user_config_overrides_default(tmp_path):
    user = tmp_path / "u.yaml"
    user.write_text("motion:\n  fps: 30\n", encoding="utf-8")
    cfg = load_config(user)
    assert cfg.get("motion.fps") == 30
    # untouched defaults remain
    assert cfg.get("mesh.target_height_m") == 1.7
