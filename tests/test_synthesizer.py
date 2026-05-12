# tests/test_synthesizer.py
from pathlib import Path
from obsidian_helper.vault import Note
from obsidian_helper.synthesizer import compute_bridges, dashboard_data, extract_proposals

def _note(name: str, audiences: list[str], summary: str = "summary") -> Note:
    text = "---\nhelper_summary: " + summary + "\n---\nbody\n"
    n = Note.from_text(Path(f"/v/{name}.md"), text)
    n.frontmatter["audiences"] = audiences
    n.frontmatter["helper_summary"] = summary
    return n

def test_compute_bridges_finds_pairs():
    notes = [
        _note("a", ["Infra", "PM"]),
        _note("b", ["Infra", "PM"]),
        _note("c", ["Infra"]),
        _note("d", ["PM", "Compliance"]),
        _note("e", ["PM", "Compliance"]),
    ]
    bridges = compute_bridges(notes)
    pairs = sorted(tuple(sorted(b["audiences"])) for b in bridges)
    assert ("Infra", "PM") in pairs
    assert ("Compliance", "PM") in pairs
    assert ("Compliance", "Infra") not in pairs  # no note has both

def test_compute_bridges_omits_pair_with_one_note():
    """A bridge needs at least 2 notes connecting two audiences."""
    notes = [_note("a", ["X", "Y"])]
    bridges = compute_bridges(notes, min_notes=2)
    assert bridges == []

def test_compute_bridges_lists_notes_under_each_pair():
    notes = [
        _note("a", ["Infra", "PM"], "A summary"),
        _note("b", ["Infra", "PM"], "B summary"),
    ]
    bridges = compute_bridges(notes, min_notes=2)
    assert len(bridges) == 1
    titles = {n["link"] for n in bridges[0]["notes"]}
    assert titles == {"a", "b"}

def test_dashboard_data_groups_by_audience():
    notes = [
        _note("a", ["Infra"]),
        _note("b", ["Infra"]),
        _note("c", ["PM"]),
    ]
    data = dashboard_data(notes, "Infra")
    titles = {n["link"] for n in data["notes"]}
    assert titles == {"a", "b"}

def test_extract_proposals_dedupes_by_name():
    notes_with_analysis = [
        ("note_a.md", [{"name": "Vendor Risk", "rationale": "..."}]),
        ("note_b.md", [{"name": "Vendor Risk", "rationale": "..."}]),
        ("note_c.md", [{"name": "Quant", "rationale": "..."}]),
    ]
    props = extract_proposals(notes_with_analysis)
    names = sorted(p["name"] for p in props)
    assert names == ["Quant", "Vendor Risk"]
    vr = next(p for p in props if p["name"] == "Vendor Risk")
    assert sorted(vr["note_links"]) == ["note_a", "note_b"]
