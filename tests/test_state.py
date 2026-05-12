from pathlib import Path
from obsidian_helper.state import State

def test_state_round_trip(tmp_path: Path):
    f = tmp_path / "state.json"
    s = State.load(f)
    s.mark_processed(Path("/v/a.md"), "hash-a")
    s.save()
    s2 = State.load(f)
    assert not s2.is_changed(Path("/v/a.md"), "hash-a")
    assert s2.is_changed(Path("/v/a.md"), "different-hash")

def test_state_missing_file_treated_as_empty(tmp_path: Path):
    s = State.load(tmp_path / "does-not-exist.json")
    assert s.is_changed(Path("/v/anything.md"), "h")

def test_state_corrupt_file_treated_as_empty(tmp_path: Path):
    f = tmp_path / "state.json"
    f.write_text("{not valid json")
    s = State.load(f)
    assert s.is_changed(Path("/v/a.md"), "h")
