from app.hashing import hash_file, hash_obj, stage_cache_key


def test_hash_obj_is_order_independent():
    assert hash_obj({"a": 1, "b": 2}) == hash_obj({"b": 2, "a": 1})
    assert hash_obj({"a": 1}) != hash_obj({"a": 2})


def test_hash_file(tmp_path):
    p = tmp_path / "f.bin"
    p.write_bytes(b"hello world")
    h1 = hash_file(p)
    assert h1 == hash_file(p)
    assert hash_file(tmp_path / "nope.bin") == "missing"
    p.write_bytes(b"changed")
    assert hash_file(p) != h1


def test_stage_cache_key_changes_with_params(tmp_path):
    p = tmp_path / "in.txt"
    p.write_text("x")
    k1 = stage_cache_key([p], {"seed": 1}, "v1")
    k2 = stage_cache_key([p], {"seed": 2}, "v1")
    k3 = stage_cache_key([p], {"seed": 1}, "v2")
    assert k1 != k2 and k1 != k3
    assert k1 == stage_cache_key([p], {"seed": 1}, "v1")
