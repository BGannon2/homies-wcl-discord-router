import pytest

from src.state import load_state, save_state


def test_missing_file_is_unseeded(tmp_path):
    assert load_state(str(tmp_path / "nope.json")) == {"posted": [], "seeded": False}


def test_corrupt_file_raises(tmp_path):
    path = tmp_path / "state.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(RuntimeError, match="^state.json is corrupt$"):
        load_state(str(path))


@pytest.mark.parametrize("content", [
    "[]",
    '{"posted": ["a"]}',
    '{"seeded": true}',
    '{"posted": "abc", "seeded": true}',
    '{"posted": ["a"], "seeded": "yes"}',
    "null",
])
def test_wrong_shape_json_raises(tmp_path, content):
    path = tmp_path / "state.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(RuntimeError, match="^state.json is corrupt$"):
        load_state(str(path))


def test_roundtrip(tmp_path):
    path = str(tmp_path / "state.json")
    state = {"posted": ["a", "b", "c"], "seeded": True}
    save_state(path, state)
    assert load_state(path) == state


def test_trims_to_500(tmp_path):
    path = str(tmp_path / "state.json")
    codes = [f"code{i:04d}" for i in range(600)]
    save_state(path, {"posted": codes, "seeded": True})
    loaded = load_state(path)
    assert len(loaded["posted"]) == 500
    assert loaded["posted"] == codes[-500:]
    assert loaded["posted"][-1] == "code0599"
