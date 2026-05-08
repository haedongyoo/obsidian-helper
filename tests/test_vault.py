# tests/test_vault.py
from pathlib import Path
from obsidian_helper.vault import scan_vault, Note, parse_frontmatter

def test_scan_returns_notes_with_hash(fixture_vault: Path):
    notes = scan_vault(fixture_vault)
    paths = sorted(n.path.name for n in notes)
    assert "note_a.md" in paths
    assert "note_b.md" in paths

def test_scan_skips_helper_directory(fixture_vault: Path):
    notes = scan_vault(fixture_vault)
    assert all("_helper" not in n.path.parts for n in notes)

def test_scan_skips_helper_skip_notes(fixture_vault: Path):
    notes = scan_vault(fixture_vault)
    assert "skip_me.md" not in [n.path.name for n in notes]

def test_scan_skips_icloud_stubs(fixture_vault: Path):
    notes = scan_vault(fixture_vault)
    assert "note_c.md" not in [n.path.name for n in notes]

def test_parse_frontmatter_with_yaml():
    text = "---\ntitle: Hi\ntags: [a]\n---\nbody here\n"
    fm, body = parse_frontmatter(text)
    assert fm == {"title": "Hi", "tags": ["a"]}
    assert body == "body here\n"

def test_parse_frontmatter_no_frontmatter():
    text = "just a body\n"
    fm, body = parse_frontmatter(text)
    assert fm == {}
    assert body == "just a body\n"

def test_note_hash_is_stable():
    text = "---\ntitle: x\n---\nbody\n"
    n1 = Note.from_text(Path("/x.md"), text)
    n2 = Note.from_text(Path("/x.md"), text)
    assert n1.content_hash == n2.content_hash

def test_note_hash_changes_with_body():
    a = Note.from_text(Path("/x.md"), "---\nt: x\n---\nbody1\n")
    b = Note.from_text(Path("/x.md"), "---\nt: x\n---\nbody2\n")
    assert a.content_hash != b.content_hash
