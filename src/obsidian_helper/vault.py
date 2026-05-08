# src/obsidian_helper/vault.py
from __future__ import annotations
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
import yaml

FRONTMATTER_RE = re.compile(r"\A---\n(.*?\n)---\n(.*)\Z", re.DOTALL)

def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Split a note into (frontmatter_dict, body_string).

    If no frontmatter is present, returns ({}, full_text).
    """
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    fm_text, body = m.group(1), m.group(2)
    fm = yaml.safe_load(fm_text) or {}
    if not isinstance(fm, dict):
        return {}, text
    return fm, body

@dataclass
class Note:
    path: Path
    text: str
    frontmatter: dict
    body: str
    content_hash: str

    @classmethod
    def from_text(cls, path: Path, text: str) -> "Note":
        fm, body = parse_frontmatter(text)
        h = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return cls(path=path, text=text, frontmatter=fm, body=body, content_hash=h)

def _is_icloud_stub_present(md_path: Path) -> bool:
    """iCloud evicts files as `.<name>.icloud` sidecars next to the original."""
    sidecar = md_path.parent / f".{md_path.name}.icloud"
    return sidecar.exists()

def _has_orphan_icloud_sidecar(parent: Path, name: str) -> bool:
    """When `<dir>/<name>` doesn't exist on disk but `.<name>.icloud` does."""
    sidecar = parent / f".{name}.icloud"
    return sidecar.exists()

def scan_vault(root: Path) -> list[Note]:
    notes: list[Note] = []
    seen_evicted: set[str] = set()
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        # Detect evicted sidecars and remember the original names to skip.
        if path.name.startswith(".") and path.name.endswith(".icloud"):
            original = path.name[1:-len(".icloud")]
            seen_evicted.add(str(path.parent / original))
            continue
        if path.suffix != ".md":
            continue
        if "_helper" in path.relative_to(root).parts:
            continue
        if str(path) in seen_evicted:
            continue
        if _is_icloud_stub_present(path):
            continue
        text = path.read_text(encoding="utf-8")
        note = Note.from_text(path, text)
        if note.frontmatter.get("helper_skip") is True:
            continue
        notes.append(note)
    return notes
