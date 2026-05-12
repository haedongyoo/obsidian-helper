# tests/test_writer.py
from pathlib import Path
from obsidian_helper.vault import Note
from obsidian_helper.writer import write_frontmatter, make_backup

def test_write_frontmatter_preserves_body_bytes(tmp_path: Path):
    p = tmp_path / "n.md"
    original = "---\ntitle: x\n---\nLine 1\nLine 2 with `code`\n— em-dash —\n"
    p.write_text(original, encoding="utf-8")
    note = Note.from_text(p, original)
    write_frontmatter(note, new_keys={"audiences": ["Infra"]}, dry_run=False, backups_dir=tmp_path / "_helper" / ".backups" / "run1", vault_root=tmp_path)
    after = p.read_text(encoding="utf-8")
    # body bytes after the closing `---\n` are byte-identical
    body_after = after.split("---\n", 2)[2]
    body_before = original.split("---\n", 2)[2]
    assert body_after == body_before

def test_write_frontmatter_merges_user_keys(tmp_path: Path):
    p = tmp_path / "n.md"
    p.write_text("---\ntitle: x\ntags: [hand]\n---\nbody\n", encoding="utf-8")
    note = Note.from_text(p, p.read_text())
    write_frontmatter(note, new_keys={"audiences": ["Infra"], "helper_summary": "a one-liner"}, dry_run=False, backups_dir=tmp_path / "bk", vault_root=tmp_path)
    fm_text = p.read_text().split("---\n")[1]
    assert "title: x" in fm_text
    assert "tags:" in fm_text
    assert "audiences:" in fm_text
    assert "helper_summary:" in fm_text

def test_write_frontmatter_adds_to_note_with_no_frontmatter(tmp_path: Path):
    p = tmp_path / "n.md"
    p.write_text("just a body, no fm\n", encoding="utf-8")
    note = Note.from_text(p, p.read_text())
    write_frontmatter(note, new_keys={"audiences": ["PM"]}, dry_run=False, backups_dir=tmp_path / "bk", vault_root=tmp_path)
    after = p.read_text()
    assert after.startswith("---\n")
    assert "audiences:" in after
    assert "just a body, no fm\n" in after

def test_dry_run_writes_nothing(tmp_path: Path):
    p = tmp_path / "n.md"
    original = "---\ntitle: x\n---\nbody\n"
    p.write_text(original, encoding="utf-8")
    note = Note.from_text(p, original)
    write_frontmatter(note, new_keys={"audiences": ["Infra"]}, dry_run=True, backups_dir=tmp_path / "bk", vault_root=tmp_path)
    assert p.read_text() == original

def test_make_backup_copies_file(tmp_path: Path):
    src = tmp_path / "v" / "a.md"
    src.parent.mkdir()
    src.write_text("hello\n")
    bdir = tmp_path / "_helper" / ".backups" / "run1"
    make_backup([src], vault_root=tmp_path / "v", backups_dir=bdir)
    assert (bdir / "a.md").read_text() == "hello\n"

def test_write_frontmatter_handles_bom_prefixed_note(tmp_path: Path):
    """A note with a UTF-8 BOM should be writeable without corrupting it."""
    p = tmp_path / "n.md"
    bom = "﻿"
    p.write_text(bom + "---\ntitle: x\n---\nbody\n", encoding="utf-8")
    # Read back the way scan_vault does (utf-8-sig strips BOM).
    text = p.read_text(encoding="utf-8-sig")
    note = Note.from_text(p, text)
    write_frontmatter(note, new_keys={"audiences": ["Infra"]}, dry_run=False, backups_dir=tmp_path / "bk", vault_root=tmp_path)
    after = p.read_text(encoding="utf-8")
    # Exactly ONE frontmatter block, body intact, no BOM in output.
    assert after.count("---\n") == 2  # opening and closing of one block
    assert "audiences:" in after
    assert "title: x" in after
    assert after.endswith("body\n")
    assert "﻿" not in after


def test_write_frontmatter_handles_non_dict_frontmatter(tmp_path: Path):
    """Frontmatter that parses to a scalar (not a dict) is treated as empty."""
    p = tmp_path / "n.md"
    p.write_text("---\njust a string\n---\nbody here\n", encoding="utf-8")
    note = Note.from_text(p, p.read_text())
    write_frontmatter(note, new_keys={"audiences": ["X"]}, dry_run=False, backups_dir=tmp_path / "bk", vault_root=tmp_path)
    after = p.read_text()
    assert "audiences:" in after
    assert "body here\n" in after


def test_atomic_write_no_partial_on_crash(tmp_path: Path, monkeypatch):
    """If os.replace is interrupted, original content survives."""
    p = tmp_path / "n.md"
    p.write_text("---\nt: x\n---\nbody\n")
    note = Note.from_text(p, p.read_text())
    # Simulate failure during replace by patching os.replace to raise.
    import os
    orig_replace = os.replace
    def fail(*a, **kw): raise RuntimeError("boom")
    monkeypatch.setattr(os, "replace", fail)
    try:
        write_frontmatter(note, new_keys={"audiences": ["X"]}, dry_run=False, backups_dir=tmp_path / "bk", vault_root=tmp_path)
    except RuntimeError:
        pass
    monkeypatch.setattr(os, "replace", orig_replace)
    # Original content is intact (write went to temp file only).
    assert p.read_text() == "---\nt: x\n---\nbody\n"


def test_dry_run_does_not_create_directories(tmp_path: Path):
    """Dry-run for dashboard / bridges / proposals must not create any directories."""
    from obsidian_helper.writer import write_dashboard, write_bridges, write_proposals
    helper_dir = tmp_path / "_helper"
    dashboards_dir = helper_dir / "Dashboards"
    write_dashboard("Infra", "story", dashboards_dir=dashboards_dir, dry_run=True)
    write_bridges([], helper_dir=helper_dir, dry_run=True)
    write_proposals([], helper_dir=helper_dir, dry_run=True)
    assert not helper_dir.exists(), f"_helper/ should not exist after dry-run, but found: {list(helper_dir.iterdir()) if helper_dir.exists() else None}"


def test_make_backup_preserves_nested_paths(tmp_path: Path):
    """Two notes with the same name in different subdirectories must not collide in backups."""
    vault = tmp_path / "vault"
    (vault / "Areas").mkdir(parents=True)
    (vault / "Projects").mkdir()
    a = vault / "Areas" / "meeting.md"
    b = vault / "Projects" / "meeting.md"
    a.write_text("areas content\n")
    b.write_text("projects content\n")
    bdir = tmp_path / "_helper" / ".backups" / "run1"
    make_backup([a, b], vault_root=vault, backups_dir=bdir)
    assert (bdir / "Areas" / "meeting.md").read_text() == "areas content\n"
    assert (bdir / "Projects" / "meeting.md").read_text() == "projects content\n"
