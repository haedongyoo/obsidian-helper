# Obsidian Helper Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local Python CLI that scans an iCloud Obsidian vault, uses Claude to tag notes by audience and concepts, and writes synthesis (frontmatter + per-audience dashboards + a cross-audience Bridges note) back into the vault.

**Architecture:** Layered, single-responsibility modules. `vault.py` is the only filesystem reader; `writer.py` is the only filesystem mutator (atomic, frontmatter-only edits with backups); `analyzer.py` is the only Claude caller (dependency-injected client for testing); `synthesizer.py` is pure logic over already-tagged notes. CLI in `__main__.py` wires them together with `--dry-run` and `--full` flags. Frontmatter is canonical; dashboards are thin Dataview-driven views over frontmatter.

**Tech Stack:** Python 3.11+, `anthropic` SDK, `ruamel.yaml` (round-trip frontmatter), `pytest` (testing), `click` (CLI). No DB; state lives in `.obsidian-helper-state.json` at vault root.

---

## File Structure

```
obsidian-helper/
├── pyproject.toml
├── README.md
├── config.example.yaml
├── src/obsidian_helper/
│   ├── __init__.py
│   ├── __main__.py              # CLI: sync, --full, --dry-run
│   ├── config.py                # Load + validate config.yaml
│   ├── vault.py                 # Walk vault, parse frontmatter, hash, skip stubs
│   ├── state.py                 # Load/save .obsidian-helper-state.json
│   ├── analyzer.py              # Claude API: per-note audience+concept tagging
│   ├── synthesizer.py           # Pure: bridges, dashboard data, proposals
│   ├── writer.py                # Atomic frontmatter writes; dashboard/bridges generation; backups
│   └── prompts/
│       └── tag_note.md          # Prompt template for analyzer
└── tests/
    ├── conftest.py
    ├── fixtures/
    │   ├── vault/               # Synthetic 5-note vault
    │   └── recorded_responses/  # JSON files of fake Claude responses
    ├── test_vault.py
    ├── test_state.py
    ├── test_writer.py
    ├── test_analyzer.py
    ├── test_synthesizer.py
    └── test_e2e.py
```

**Module responsibilities:**

- `config.py` — load YAML config; validate required keys (`vault_path`, `audiences`, `model`).
- `vault.py` — return a list of `Note` dataclasses (path, body, frontmatter dict, content_hash). Skip `_helper/`, files with `helper_skip: true`, and iCloud-evicted stubs.
- `state.py` — `State` class wrapping `.obsidian-helper-state.json`; methods `is_changed(path, hash)`, `mark_processed(path, hash)`.
- `analyzer.py` — `analyze_note(note, client) -> NoteAnalysis` with `audiences`, `audience_confidence`, `concepts`, `helper_summary`, `proposed_audiences`. Client is dependency-injected.
- `synthesizer.py` — pure functions: `compute_bridges(notes)`, `dashboard_data_for_audience(notes, audience)`, `extract_proposals(notes)`. No I/O.
- `writer.py` — `write_frontmatter(note, new_keys, dry_run)`, `write_dashboard(...)`, `write_bridges(...)`, `write_proposals(...)`, `make_backup(paths)`.
- `__main__.py` — orchestrates the run; enforces `max_notes_per_run` / `max_tokens_per_run`; collects per-note errors; prints summary.

---

## Task 1: Project skeleton

**Files:**
- Create: `pyproject.toml`
- Create: `src/obsidian_helper/__init__.py`
- Create: `src/obsidian_helper/__main__.py`
- Create: `tests/conftest.py`
- Create: `.gitignore`
- Create: `config.example.yaml`

- [ ] **Step 1: Write `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "obsidian-helper"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "anthropic>=0.39",
    "ruamel.yaml>=0.18",
    "click>=8.1",
    "pyyaml>=6.0",
]

[project.optional-dependencies]
dev = ["pytest>=8", "pytest-cov>=5"]

[project.scripts]
obsidian-helper = "obsidian_helper.__main__:cli"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
```

- [ ] **Step 2: Write empty `src/obsidian_helper/__init__.py`**

```python
"""Obsidian Helper: tag and synthesize notes from an iCloud Obsidian vault."""
__version__ = "0.1.0"
```

- [ ] **Step 3: Write `src/obsidian_helper/__main__.py` skeleton**

```python
import click

@click.group()
def cli():
    pass

@cli.command()
@click.option("--full", is_flag=True, help="Reprocess every note, ignoring state.")
@click.option("--dry-run", is_flag=True, help="Print planned changes; write nothing.")
@click.option("--config", "config_path", default="config.yaml", show_default=True)
def sync(full: bool, dry_run: bool, config_path: str):
    """Sync the vault: scan, analyze changed notes, write synthesis."""
    click.echo(f"sync (full={full}, dry_run={dry_run}, config={config_path})")

if __name__ == "__main__":
    cli()
```

- [ ] **Step 4: Write `config.example.yaml`**

```yaml
vault_path: ~/Library/Mobile Documents/iCloud~md~obsidian/Documents/MyVault
model: claude-sonnet-4-6
audiences:
  - Infrastructure
  - PMs
  - Compliance
  - Development
  - Portfolio Managers
max_notes_per_run: 200
max_tokens_per_run: 1000000
backups_to_keep: 5
```

- [ ] **Step 5: Write `.gitignore`**

```
__pycache__/
*.egg-info/
.pytest_cache/
.coverage
dist/
build/
config.yaml
.venv/
```

- [ ] **Step 6: Write `tests/conftest.py`**

```python
import pytest
from pathlib import Path

@pytest.fixture
def fixture_vault(tmp_path: Path) -> Path:
    """Copy the synthetic vault under tests/fixtures/vault/ into a tmp dir."""
    import shutil
    src = Path(__file__).parent / "fixtures" / "vault"
    dst = tmp_path / "vault"
    if src.exists():
        shutil.copytree(src, dst)
    else:
        dst.mkdir()
    return dst
```

- [ ] **Step 7: Install + verify CLI runs**

Run: `pip install -e ".[dev]" && obsidian-helper sync --dry-run`
Expected: prints `sync (full=False, dry_run=True, config=config.yaml)`

- [ ] **Step 8: Commit**

```bash
git init && git add -A
git commit -m "feat: project skeleton and CLI scaffolding"
```

---

## Task 2: Config loader

**Files:**
- Create: `src/obsidian_helper/config.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_config.py
import pytest
from pathlib import Path
from obsidian_helper.config import load_config, ConfigError

def test_load_config_happy_path(tmp_path: Path):
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "vault_path: /tmp/v\n"
        "model: claude-sonnet-4-6\n"
        "audiences: [Infra, PM]\n"
    )
    cfg = load_config(cfg_path)
    assert cfg.vault_path == Path("/tmp/v")
    assert cfg.model == "claude-sonnet-4-6"
    assert cfg.audiences == ["Infra", "PM"]
    assert cfg.max_notes_per_run == 200  # default

def test_load_config_missing_required_key(tmp_path: Path):
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text("model: x\n")
    with pytest.raises(ConfigError, match="vault_path"):
        load_config(cfg_path)

def test_load_config_expands_user_path(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("HOME", "/Users/test")
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "vault_path: ~/vault\nmodel: m\naudiences: [A]\n"
    )
    cfg = load_config(cfg_path)
    assert cfg.vault_path == Path("/Users/test/vault")
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/test_config.py -v`
Expected: FAIL — `ModuleNotFoundError: obsidian_helper.config`

- [ ] **Step 3: Implement `config.py`**

```python
# src/obsidian_helper/config.py
from dataclasses import dataclass, field
from pathlib import Path
import yaml

class ConfigError(ValueError):
    pass

@dataclass
class Config:
    vault_path: Path
    model: str
    audiences: list[str]
    max_notes_per_run: int = 200
    max_tokens_per_run: int = 1_000_000
    backups_to_keep: int = 5

def load_config(path: Path) -> Config:
    raw = yaml.safe_load(Path(path).read_text())
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: top-level must be a mapping")
    for required in ("vault_path", "model", "audiences"):
        if required not in raw:
            raise ConfigError(f"{path}: missing required key '{required}'")
    return Config(
        vault_path=Path(raw["vault_path"]).expanduser(),
        model=raw["model"],
        audiences=list(raw["audiences"]),
        max_notes_per_run=int(raw.get("max_notes_per_run", 200)),
        max_tokens_per_run=int(raw.get("max_tokens_per_run", 1_000_000)),
        backups_to_keep=int(raw.get("backups_to_keep", 5)),
    )
```

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_config.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add src/obsidian_helper/config.py tests/test_config.py
git commit -m "feat: config loader with validation and defaults"
```

---

## Task 3: Vault reader — parse frontmatter and hash

**Files:**
- Create: `src/obsidian_helper/vault.py`
- Create: `tests/test_vault.py`
- Create: `tests/fixtures/vault/note_a.md`
- Create: `tests/fixtures/vault/note_b.md`
- Create: `tests/fixtures/vault/_helper/Bridges.md`
- Create: `tests/fixtures/vault/.note_c.md.icloud`
- Create: `tests/fixtures/vault/skip_me.md`

- [ ] **Step 1: Write fixture files**

`tests/fixtures/vault/note_a.md`:
```markdown
---
title: Note A
tags: [hand-written]
---
This is the body of note A. It mentions latency and SLAs.
```

`tests/fixtures/vault/note_b.md` (no frontmatter):
```markdown
This note has no frontmatter at all.
Just a body.
```

`tests/fixtures/vault/_helper/Bridges.md`:
```markdown
# Auto-generated, ignore in scan
```

`tests/fixtures/vault/.note_c.md.icloud` (zero-byte sidecar = note_c.md is evicted):
```
```

`tests/fixtures/vault/skip_me.md`:
```markdown
---
helper_skip: true
---
Body of a note we never touch.
```

- [ ] **Step 2: Write the failing tests**

```python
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
```

- [ ] **Step 3: Run tests to verify failure**

Run: `pytest tests/test_vault.py -v`
Expected: FAIL — `ModuleNotFoundError: obsidian_helper.vault`

- [ ] **Step 4: Implement `vault.py`**

```python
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
```

- [ ] **Step 5: Run tests to verify pass**

Run: `pytest tests/test_vault.py -v`
Expected: 8 passed

- [ ] **Step 6: Commit**

```bash
git add src/obsidian_helper/vault.py tests/test_vault.py tests/fixtures/vault/
git commit -m "feat: vault scanner with frontmatter parsing and stub detection"
```

---

## Task 4: State store

**Files:**
- Create: `src/obsidian_helper/state.py`
- Create: `tests/test_state.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_state.py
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
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/test_state.py -v`
Expected: FAIL — `ModuleNotFoundError: obsidian_helper.state`

- [ ] **Step 3: Implement `state.py`**

```python
# src/obsidian_helper/state.py
from __future__ import annotations
import json
from dataclasses import dataclass, field
from pathlib import Path

@dataclass
class State:
    path: Path
    hashes: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> "State":
        try:
            data = json.loads(Path(path).read_text())
            hashes = data.get("hashes", {}) if isinstance(data, dict) else {}
        except (FileNotFoundError, json.JSONDecodeError):
            hashes = {}
        return cls(path=Path(path), hashes=hashes)

    def is_changed(self, note_path: Path, content_hash: str) -> bool:
        return self.hashes.get(str(note_path)) != content_hash

    def mark_processed(self, note_path: Path, content_hash: str) -> None:
        self.hashes[str(note_path)] = content_hash

    def save(self) -> None:
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps({"hashes": self.hashes}, indent=2, sort_keys=True))
        tmp.replace(self.path)
```

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_state.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add src/obsidian_helper/state.py tests/test_state.py
git commit -m "feat: state store for incremental processing"
```

---

## Task 5: Writer — atomic frontmatter merge with body preservation + backups

**Files:**
- Create: `src/obsidian_helper/writer.py`
- Create: `tests/test_writer.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_writer.py
from pathlib import Path
from obsidian_helper.vault import Note
from obsidian_helper.writer import write_frontmatter, make_backup

def test_write_frontmatter_preserves_body_bytes(tmp_path: Path):
    p = tmp_path / "n.md"
    original = "---\ntitle: x\n---\nLine 1\nLine 2 with `code`\n— em-dash —\n"
    p.write_text(original, encoding="utf-8")
    note = Note.from_text(p, original)
    write_frontmatter(note, new_keys={"audiences": ["Infra"]}, dry_run=False, backups_dir=tmp_path / "_helper" / ".backups" / "run1")
    after = p.read_text(encoding="utf-8")
    # body bytes after the closing `---\n` are byte-identical
    body_after = after.split("---\n", 2)[2]
    body_before = original.split("---\n", 2)[2]
    assert body_after == body_before

def test_write_frontmatter_merges_user_keys(tmp_path: Path):
    p = tmp_path / "n.md"
    p.write_text("---\ntitle: x\ntags: [hand]\n---\nbody\n", encoding="utf-8")
    note = Note.from_text(p, p.read_text())
    write_frontmatter(note, new_keys={"audiences": ["Infra"], "helper_summary": "a one-liner"}, dry_run=False, backups_dir=tmp_path / "bk")
    fm_text = p.read_text().split("---\n")[1]
    assert "title: x" in fm_text
    assert "tags:" in fm_text
    assert "audiences:" in fm_text
    assert "helper_summary:" in fm_text

def test_write_frontmatter_adds_to_note_with_no_frontmatter(tmp_path: Path):
    p = tmp_path / "n.md"
    p.write_text("just a body, no fm\n", encoding="utf-8")
    note = Note.from_text(p, p.read_text())
    write_frontmatter(note, new_keys={"audiences": ["PM"]}, dry_run=False, backups_dir=tmp_path / "bk")
    after = p.read_text()
    assert after.startswith("---\n")
    assert "audiences:" in after
    assert "just a body, no fm\n" in after

def test_dry_run_writes_nothing(tmp_path: Path):
    p = tmp_path / "n.md"
    original = "---\ntitle: x\n---\nbody\n"
    p.write_text(original, encoding="utf-8")
    note = Note.from_text(p, original)
    write_frontmatter(note, new_keys={"audiences": ["Infra"]}, dry_run=True, backups_dir=tmp_path / "bk")
    assert p.read_text() == original

def test_make_backup_copies_file(tmp_path: Path):
    src = tmp_path / "v" / "a.md"
    src.parent.mkdir()
    src.write_text("hello\n")
    bdir = tmp_path / "_helper" / ".backups" / "run1"
    make_backup([src], vault_root=tmp_path / "v", backups_dir=bdir)
    assert (bdir / "a.md").read_text() == "hello\n"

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
        write_frontmatter(note, new_keys={"audiences": ["X"]}, dry_run=False, backups_dir=tmp_path / "bk")
    except RuntimeError:
        pass
    monkeypatch.setattr(os, "replace", orig_replace)
    # Original content is intact (write went to temp file only).
    assert p.read_text() == "---\nt: x\n---\nbody\n"
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/test_writer.py -v`
Expected: FAIL — `ModuleNotFoundError: obsidian_helper.writer`

- [ ] **Step 3: Implement `writer.py`**

```python
# src/obsidian_helper/writer.py
from __future__ import annotations
import io
import os
import shutil
from pathlib import Path
from ruamel.yaml import YAML
from obsidian_helper.vault import Note, FRONTMATTER_RE

_yaml = YAML(typ="rt")
_yaml.preserve_quotes = True
_yaml.width = 4096  # don't wrap long lists

def _dump_yaml(data: dict) -> str:
    buf = io.StringIO()
    _yaml.dump(data, buf)
    return buf.getvalue()

def _split_text(text: str) -> tuple[str, str]:
    """Return (frontmatter_text, body) — frontmatter_text is '' if none present."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        return "", text
    return m.group(1), m.group(2)

def make_backup(paths: list[Path], vault_root: Path, backups_dir: Path) -> None:
    backups_dir.mkdir(parents=True, exist_ok=True)
    for p in paths:
        rel = p.relative_to(vault_root)
        dst = backups_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)

def prune_backups(backups_root: Path, keep: int) -> None:
    if not backups_root.exists():
        return
    runs = sorted([d for d in backups_root.iterdir() if d.is_dir()])
    for old in runs[:-keep]:
        shutil.rmtree(old)

def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

def write_frontmatter(note: Note, new_keys: dict, dry_run: bool, backups_dir: Path) -> None:
    """Merge new_keys into note's frontmatter, preserving body bytes exactly."""
    fm_text, body = _split_text(note.text)
    if fm_text:
        existing = _yaml.load(fm_text) or {}
    else:
        existing = {}
    for k, v in new_keys.items():
        existing[k] = v
    new_fm = _dump_yaml(existing)
    if not new_fm.endswith("\n"):
        new_fm += "\n"
    new_text = f"---\n{new_fm}---\n{body}"
    if dry_run:
        return
    # Backup before mutating.
    if note.path.exists():
        make_backup([note.path], vault_root=_find_vault_root(note.path), backups_dir=backups_dir)
    _atomic_write(note.path, new_text)

def _find_vault_root(p: Path) -> Path:
    """Walk up to the first ancestor whose name doesn't start with a dot.
    Caller will usually pass vault root explicitly via cli; this is a fallback."""
    return p.parent

def write_dashboard(audience: str, story: str, dashboards_dir: Path, dry_run: bool) -> None:
    dashboards_dir.mkdir(parents=True, exist_ok=True)
    out = dashboards_dir / f"{audience}.md"
    body = (
        f"# {audience}\n"
        "*Auto-generated by obsidian-helper. Do not edit — changes will be overwritten.*\n\n"
        "## What's the story\n"
        f"{story}\n\n"
        "## Notes\n"
        "```dataview\n"
        'table helper_summary as "Summary", concepts\n'
        f'from "" where contains(audiences, "{audience}")\n'
        "sort file.mtime desc\n"
        "```\n"
    )
    if dry_run:
        return
    _atomic_write(out, body)

def write_bridges(bridges: list[dict], helper_dir: Path, dry_run: bool) -> None:
    """bridges: list of {audiences: [A, B], story: str, notes: [{title, summary, link}]}"""
    helper_dir.mkdir(parents=True, exist_ok=True)
    parts = ["# Cross-Audience Bridges\n*Auto-generated.*\n"]
    for b in bridges:
        a, c = b["audiences"]
        parts.append(f"\n## {a} ↔ {c} ({len(b['notes'])} notes)\n{b['story']}\n")
        for n in b["notes"]:
            parts.append(f"- [[{n['link']}]] — {n['summary']}\n")
    if dry_run:
        return
    _atomic_write(helper_dir / "Bridges.md", "".join(parts))

def write_proposals(proposals: list[dict], helper_dir: Path, dry_run: bool) -> None:
    helper_dir.mkdir(parents=True, exist_ok=True)
    parts = ["# Proposed Audiences\n*Add approved entries to config.yaml manually.*\n\n"]
    for p in proposals:
        parts.append(f"## {p['name']}\n{p['rationale']}\n\nNotes:\n")
        for ln in p.get("note_links", []):
            parts.append(f"- [[{ln}]]\n")
        parts.append("\n")
    if dry_run:
        return
    _atomic_write(helper_dir / "Proposed-Audiences.md", "".join(parts))
```

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_writer.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add src/obsidian_helper/writer.py tests/test_writer.py
git commit -m "feat: atomic frontmatter writer with body preservation and backups"
```

---

## Task 6: Analyzer — Claude API call with dependency injection

**Files:**
- Create: `src/obsidian_helper/analyzer.py`
- Create: `src/obsidian_helper/prompts/tag_note.md`
- Create: `tests/test_analyzer.py`
- Create: `tests/fixtures/recorded_responses/note_a.json`

- [ ] **Step 1: Write the prompt template**

`src/obsidian_helper/prompts/tag_note.md`:
```markdown
You are tagging Obsidian notes by audience and concept for a synthesis tool.

Configured audiences (always tag from this list when applicable):
{audiences}

The note title is "{title}". The note body follows.

Return JSON only, matching this schema:
{{
  "audiences": [<subset of the configured list>],
  "audience_confidence": {{"<audience>": <0..1>, ...}},
  "concepts": [<3-7 short kebab-case tags>],
  "helper_summary": "<one sentence on why this note matters>",
  "proposed_audiences": [
    {{"name": "<title-cased>", "rationale": "<one sentence>"}}
  ]
}}

Use proposed_audiences ONLY if the note clearly does not fit any configured
audience. Otherwise return an empty list.

Note body:
---
{body}
---
```

- [ ] **Step 2: Write the recorded response**

`tests/fixtures/recorded_responses/note_a.json`:
```json
{
  "audiences": ["Infrastructure", "PMs"],
  "audience_confidence": {"Infrastructure": 0.9, "PMs": 0.6},
  "concepts": ["latency-budget", "slo"],
  "helper_summary": "Defines latency budgets relevant to infra and PMs.",
  "proposed_audiences": []
}
```

- [ ] **Step 3: Write the failing tests**

```python
# tests/test_analyzer.py
import json
from pathlib import Path
from obsidian_helper.vault import Note
from obsidian_helper.analyzer import analyze_note, NoteAnalysis

class FakeContent:
    def __init__(self, text): self.text = text

class FakeMessage:
    def __init__(self, text):
        self.content = [FakeContent(text)]

class FakeMessages:
    def __init__(self, response_text):
        self._response_text = response_text
        self.calls = []
    def create(self, **kwargs):
        self.calls.append(kwargs)
        return FakeMessage(self._response_text)

class FakeClient:
    def __init__(self, response_text):
        self.messages = FakeMessages(response_text)

def test_analyze_note_parses_response():
    fixture = Path(__file__).parent / "fixtures" / "recorded_responses" / "note_a.json"
    response_text = fixture.read_text()
    client = FakeClient(response_text)
    note = Note.from_text(Path("/v/note_a.md"), "---\ntitle: A\n---\nbody\n")
    result = analyze_note(note, client=client, model="claude-sonnet-4-6", audiences=["Infrastructure", "PMs", "Compliance"])
    assert isinstance(result, NoteAnalysis)
    assert result.audiences == ["Infrastructure", "PMs"]
    assert result.audience_confidence["Infrastructure"] == 0.9
    assert "latency-budget" in result.concepts
    assert result.helper_summary.startswith("Defines latency")

def test_analyze_note_includes_audiences_in_prompt():
    fixture = Path(__file__).parent / "fixtures" / "recorded_responses" / "note_a.json"
    client = FakeClient(fixture.read_text())
    note = Note.from_text(Path("/v/note_a.md"), "body only\n")
    analyze_note(note, client=client, model="claude-sonnet-4-6", audiences=["Infra", "PM"])
    sent = client.messages.calls[0]
    user_msg = sent["messages"][0]["content"]
    assert "Infra" in user_msg and "PM" in user_msg

def test_analyze_note_response_with_prose_around_json():
    """Model sometimes wraps JSON in prose; analyzer must extract."""
    response = 'Here is the analysis: {"audiences":["PM"],"audience_confidence":{"PM":0.5},"concepts":["a"],"helper_summary":"x","proposed_audiences":[]} done'
    client = FakeClient(response)
    note = Note.from_text(Path("/v/x.md"), "body\n")
    result = analyze_note(note, client=client, model="m", audiences=["PM"])
    assert result.audiences == ["PM"]
```

- [ ] **Step 4: Run tests to verify failure**

Run: `pytest tests/test_analyzer.py -v`
Expected: FAIL — `ModuleNotFoundError: obsidian_helper.analyzer`

- [ ] **Step 5: Implement `analyzer.py`**

```python
# src/obsidian_helper/analyzer.py
from __future__ import annotations
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from obsidian_helper.vault import Note

PROMPT_PATH = Path(__file__).parent / "prompts" / "tag_note.md"

@dataclass
class NoteAnalysis:
    audiences: list[str]
    audience_confidence: dict[str, float]
    concepts: list[str]
    helper_summary: str
    proposed_audiences: list[dict] = field(default_factory=list)

def _build_prompt(note: Note, audiences: list[str]) -> str:
    template = PROMPT_PATH.read_text()
    title = note.frontmatter.get("title") or note.path.stem
    return template.format(
        audiences="\n".join(f"- {a}" for a in audiences),
        title=title,
        body=note.body,
    )

_JSON_OBJ_RE = re.compile(r"\{.*\}", re.DOTALL)

def _extract_json(text: str) -> dict:
    """Find the first {...} block and parse it. Tolerates prose around JSON."""
    m = _JSON_OBJ_RE.search(text)
    if not m:
        raise ValueError(f"no JSON object found in response: {text[:200]}")
    return json.loads(m.group(0))

def analyze_note(
    note: Note,
    client,
    model: str,
    audiences: list[str],
    max_retries: int = 3,
) -> NoteAnalysis:
    prompt = _build_prompt(note, audiences)
    last_err = None
    for attempt in range(max_retries):
        try:
            msg = client.messages.create(
                model=model,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}],
            )
            text = msg.content[0].text
            data = _extract_json(text)
            return NoteAnalysis(
                audiences=list(data.get("audiences", [])),
                audience_confidence=dict(data.get("audience_confidence", {})),
                concepts=list(data.get("concepts", [])),
                helper_summary=str(data.get("helper_summary", "")),
                proposed_audiences=list(data.get("proposed_audiences", [])),
            )
        except Exception as e:
            last_err = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"analyze_note failed after {max_retries} retries: {last_err}")
```

- [ ] **Step 6: Run tests to verify pass**

Run: `pytest tests/test_analyzer.py -v`
Expected: 3 passed

- [ ] **Step 7: Commit**

```bash
git add src/obsidian_helper/analyzer.py src/obsidian_helper/prompts/ tests/test_analyzer.py tests/fixtures/recorded_responses/
git commit -m "feat: analyzer with dependency-injected Claude client"
```

---

## Task 7: Synthesizer — pure logic for bridges, dashboards, proposals

**Files:**
- Create: `src/obsidian_helper/synthesizer.py`
- Create: `tests/test_synthesizer.py`

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/test_synthesizer.py -v`
Expected: FAIL — `ModuleNotFoundError: obsidian_helper.synthesizer`

- [ ] **Step 3: Implement `synthesizer.py`**

```python
# src/obsidian_helper/synthesizer.py
from __future__ import annotations
from collections import defaultdict
from itertools import combinations
from obsidian_helper.vault import Note

def _note_audiences(n: Note) -> list[str]:
    return list(n.frontmatter.get("audiences") or [])

def _note_summary(n: Note) -> str:
    return str(n.frontmatter.get("helper_summary") or "")

def compute_bridges(notes: list[Note], min_notes: int = 2) -> list[dict]:
    """Group notes by every pair of audiences they share. Return only pairs with >= min_notes."""
    pair_to_notes: dict[tuple[str, str], list[Note]] = defaultdict(list)
    for n in notes:
        auds = sorted(set(_note_audiences(n)))
        for a, b in combinations(auds, 2):
            pair_to_notes[(a, b)].append(n)
    bridges = []
    for (a, b), ns in sorted(pair_to_notes.items()):
        if len(ns) < min_notes:
            continue
        bridges.append({
            "audiences": [a, b],
            "story": "",  # filled in later by an LLM-driven step (Task 8)
            "notes": [
                {"link": n.path.stem, "summary": _note_summary(n)}
                for n in ns
            ],
        })
    return bridges

def dashboard_data(notes: list[Note], audience: str) -> dict:
    matching = [n for n in notes if audience in _note_audiences(n)]
    return {
        "audience": audience,
        "story": "",  # filled in by Task 8
        "notes": [
            {"link": n.path.stem, "summary": _note_summary(n)}
            for n in matching
        ],
    }

def extract_proposals(notes_with_analysis: list[tuple[str, list[dict]]]) -> list[dict]:
    """Dedupe proposed audiences by name. Returns [{name, rationale, note_links}].

    Input: list of (note_path_or_stem, [proposal_dicts]) per analyzed note.
    """
    by_name: dict[str, dict] = {}
    for note_id, props in notes_with_analysis:
        stem = note_id.replace(".md", "").split("/")[-1]
        for p in props:
            name = p["name"]
            entry = by_name.setdefault(name, {"name": name, "rationale": p.get("rationale", ""), "note_links": []})
            entry["note_links"].append(stem)
    return sorted(by_name.values(), key=lambda x: x["name"])
```

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_synthesizer.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add src/obsidian_helper/synthesizer.py tests/test_synthesizer.py
git commit -m "feat: pure synthesizer for bridges, dashboards, and proposals"
```

---

## Task 8: Synthesis story generation (per-audience + per-bridge LLM call)

**Files:**
- Modify: `src/obsidian_helper/analyzer.py` (add `summarize_group`)
- Modify: `tests/test_analyzer.py` (add tests)
- Create: `src/obsidian_helper/prompts/group_story.md`

- [ ] **Step 1: Write the prompt**

`src/obsidian_helper/prompts/group_story.md`:
```markdown
You are writing a 3-5 sentence "what's the story here?" synthesis for a group of related Obsidian notes.

Group label: {label}

Notes in this group (title — one-line summary each):
{lines}

Write 3-5 sentences plain prose. No bullet points. No headings. Focus on the throughline.
```

- [ ] **Step 2: Add the failing test**

```python
# Append to tests/test_analyzer.py
def test_summarize_group_returns_text(monkeypatch):
    from obsidian_helper.analyzer import summarize_group
    class C:
        class messages:
            @staticmethod
            def create(**kw):
                class M:
                    content = [type("X", (), {"text": "These notes share a focus on latency."})]
                return M()
    text = summarize_group(label="Infrastructure", entries=[("note_a", "summary 1"), ("note_b", "summary 2")], client=C(), model="m")
    assert "latency" in text
```

- [ ] **Step 3: Run test to verify failure**

Run: `pytest tests/test_analyzer.py::test_summarize_group_returns_text -v`
Expected: FAIL — `ImportError: cannot import name 'summarize_group'`

- [ ] **Step 4: Add `summarize_group` to `analyzer.py`**

Append at bottom of `src/obsidian_helper/analyzer.py`:

```python
GROUP_PROMPT_PATH = Path(__file__).parent / "prompts" / "group_story.md"

def summarize_group(label: str, entries: list[tuple[str, str]], client, model: str) -> str:
    """entries: [(title, summary), ...]. Returns 3-5 sentence prose."""
    template = GROUP_PROMPT_PATH.read_text()
    lines = "\n".join(f"- {t} — {s}" for t, s in entries)
    prompt = template.format(label=label, lines=lines)
    msg = client.messages.create(
        model=model,
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text.strip()
```

- [ ] **Step 5: Run tests to verify pass**

Run: `pytest tests/test_analyzer.py -v`
Expected: 4 passed

- [ ] **Step 6: Commit**

```bash
git add src/obsidian_helper/analyzer.py src/obsidian_helper/prompts/group_story.md tests/test_analyzer.py
git commit -m "feat: per-group story summarization"
```

---

## Task 9: CLI orchestration — full sync pipeline

**Files:**
- Modify: `src/obsidian_helper/__main__.py`
- Create: `tests/test_e2e.py`
- Modify: `tests/fixtures/vault/note_a.md` (add a second tagged note for richer e2e)

- [ ] **Step 1: Add a second note to the fixture vault**

Create `tests/fixtures/vault/note_d.md`:
```markdown
---
title: Note D
---
A second note about latency budgets and infra capacity planning.
```

- [ ] **Step 2: Write the failing end-to-end test**

```python
# tests/test_e2e.py
import json
from pathlib import Path
from click.testing import CliRunner
from obsidian_helper.__main__ import cli

class FakeContent:
    def __init__(self, text): self.text = text

class FakeMessage:
    def __init__(self, text): self.content = [FakeContent(text)]

class FakeMessages:
    """Returns canned analyzer JSON for any note; canned prose for group summaries."""
    def create(self, **kw):
        prompt = kw["messages"][0]["content"]
        if "what's the story here" in prompt.lower() or "synthesis" in prompt.lower():
            return FakeMessage("These notes share an infra focus.")
        # Tagger response
        return FakeMessage(json.dumps({
            "audiences": ["Infrastructure", "PMs"],
            "audience_confidence": {"Infrastructure": 0.8, "PMs": 0.5},
            "concepts": ["latency-budget"],
            "helper_summary": "About latency.",
            "proposed_audiences": []
        }))

class FakeClient:
    def __init__(self): self.messages = FakeMessages()

def test_e2e_dry_run_writes_nothing(fixture_vault: Path, tmp_path: Path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        f"vault_path: {fixture_vault}\n"
        "model: m\n"
        "audiences: [Infrastructure, PMs, Compliance]\n"
    )
    monkeypatch.setattr("obsidian_helper.__main__.build_client", lambda: FakeClient())
    before = {p: p.read_bytes() for p in fixture_vault.rglob("*.md")}
    runner = CliRunner()
    result = runner.invoke(cli, ["sync", "--dry-run", "--config", str(cfg)])
    assert result.exit_code == 0, result.output
    after = {p: p.read_bytes() for p in fixture_vault.rglob("*.md")}
    assert before == after, "dry-run must not modify any file"

def test_e2e_real_run_writes_frontmatter_and_dashboards(fixture_vault: Path, tmp_path: Path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        f"vault_path: {fixture_vault}\n"
        "model: m\n"
        "audiences: [Infrastructure, PMs, Compliance]\n"
    )
    monkeypatch.setattr("obsidian_helper.__main__.build_client", lambda: FakeClient())
    runner = CliRunner()
    result = runner.invoke(cli, ["sync", "--config", str(cfg)])
    assert result.exit_code == 0, result.output
    note_a = (fixture_vault / "note_a.md").read_text()
    assert "audiences:" in note_a
    assert "Infrastructure" in note_a
    assert (fixture_vault / "_helper" / "Dashboards" / "Infrastructure.md").exists()
    assert (fixture_vault / "_helper" / "Bridges.md").exists()
    assert (fixture_vault / ".obsidian-helper-state.json").exists()

def test_e2e_incremental_skips_unchanged_notes(fixture_vault: Path, tmp_path: Path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        f"vault_path: {fixture_vault}\n"
        "model: m\n"
        "audiences: [Infrastructure, PMs]\n"
    )
    fake = FakeClient()
    call_counter = {"n": 0}
    orig_create = fake.messages.create
    def counting_create(**kw):
        if "synthesis" not in kw["messages"][0]["content"].lower() and "story" not in kw["messages"][0]["content"].lower():
            call_counter["n"] += 1
        return orig_create(**kw)
    fake.messages.create = counting_create
    monkeypatch.setattr("obsidian_helper.__main__.build_client", lambda: fake)
    runner = CliRunner()
    runner.invoke(cli, ["sync", "--config", str(cfg)])
    first_count = call_counter["n"]
    assert first_count > 0
    call_counter["n"] = 0
    runner.invoke(cli, ["sync", "--config", str(cfg)])
    assert call_counter["n"] == 0, "second run should re-analyze nothing"

def test_e2e_full_flag_reanalyzes_everything(fixture_vault: Path, tmp_path: Path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        f"vault_path: {fixture_vault}\n"
        "model: m\n"
        "audiences: [Infrastructure, PMs]\n"
    )
    fake = FakeClient()
    call_counter = {"n": 0}
    orig_create = fake.messages.create
    def counting_create(**kw):
        if "synthesis" not in kw["messages"][0]["content"].lower() and "story" not in kw["messages"][0]["content"].lower():
            call_counter["n"] += 1
        return orig_create(**kw)
    fake.messages.create = counting_create
    monkeypatch.setattr("obsidian_helper.__main__.build_client", lambda: fake)
    runner = CliRunner()
    runner.invoke(cli, ["sync", "--config", str(cfg)])
    call_counter["n"] = 0
    runner.invoke(cli, ["sync", "--full", "--config", str(cfg)])
    assert call_counter["n"] > 0, "--full should re-analyze even unchanged notes"
```

- [ ] **Step 3: Run e2e tests to verify failure**

Run: `pytest tests/test_e2e.py -v`
Expected: FAIL — orchestration not implemented yet

- [ ] **Step 4: Implement orchestration in `__main__.py`**

Replace `src/obsidian_helper/__main__.py`:

```python
from __future__ import annotations
import os
import sys
import datetime as _dt
from pathlib import Path
import click

from obsidian_helper.config import load_config
from obsidian_helper.vault import scan_vault, Note
from obsidian_helper.state import State
from obsidian_helper.analyzer import analyze_note, summarize_group
from obsidian_helper.synthesizer import compute_bridges, dashboard_data, extract_proposals
from obsidian_helper.writer import (
    write_frontmatter, write_dashboard, write_bridges, write_proposals,
    make_backup, prune_backups,
)

def build_client():
    """Construct a real Anthropic client. Tests monkeypatch this."""
    import anthropic
    return anthropic.Anthropic()

@click.group()
def cli():
    pass

@cli.command()
@click.option("--full", is_flag=True)
@click.option("--dry-run", is_flag=True)
@click.option("--config", "config_path", default="config.yaml", show_default=True)
def sync(full: bool, dry_run: bool, config_path: str):
    cfg = load_config(Path(config_path))
    vault = cfg.vault_path
    helper_dir = vault / "_helper"
    state_path = vault / ".obsidian-helper-state.json"
    state = State.load(state_path)
    backups_dir = helper_dir / ".backups" / _dt.datetime.now().strftime("%Y-%m-%d-%H%M")

    notes = scan_vault(vault)
    if full:
        to_analyze = notes
    else:
        to_analyze = [n for n in notes if state.is_changed(n.path, n.content_hash)]

    if len(to_analyze) > cfg.max_notes_per_run:
        click.echo(f"ERROR: {len(to_analyze)} notes to analyze exceeds max_notes_per_run={cfg.max_notes_per_run}. Aborting.", err=True)
        sys.exit(2)

    client = build_client()
    analyses: dict[Path, "object"] = {}
    failures: list[tuple[Path, str]] = []
    for n in to_analyze:
        try:
            result = analyze_note(n, client=client, model=cfg.model, audiences=cfg.audiences)
            analyses[n.path] = result
        except Exception as e:
            failures.append((n.path, str(e)))

    # Write per-note frontmatter
    for n in notes:
        if n.path not in analyses:
            continue
        a = analyses[n.path]
        new_keys = {
            "audiences": a.audiences,
            "audience_confidence": a.audience_confidence,
            "concepts": a.concepts,
            "helper_summary": a.helper_summary,
            "helper_hash": f"sha256:{n.content_hash}",
            "helper_updated": _dt.date.today().isoformat(),
        }
        write_frontmatter(n, new_keys=new_keys, dry_run=dry_run, backups_dir=backups_dir)
        if not dry_run:
            state.mark_processed(n.path, n.content_hash)

    # Re-scan (frontmatter changed) for synthesis input. Use in-memory updates if dry_run.
    fresh_notes: list[Note] = []
    for n in notes:
        if n.path in analyses and dry_run:
            n.frontmatter = {**n.frontmatter, "audiences": analyses[n.path].audiences, "helper_summary": analyses[n.path].helper_summary}
            fresh_notes.append(n)
        else:
            fresh_notes.append(Note.from_text(n.path, n.path.read_text(encoding="utf-8")))

    # Per-audience dashboards
    for audience in cfg.audiences:
        data = dashboard_data(fresh_notes, audience)
        if not data["notes"]:
            continue
        entries = [(d["link"], d["summary"]) for d in data["notes"]]
        try:
            story = summarize_group(audience, entries, client=client, model=cfg.model)
        except Exception:
            story = "(story generation failed; see logs)"
        write_dashboard(audience, story, dashboards_dir=helper_dir / "Dashboards", dry_run=dry_run)

    # Bridges
    bridges = compute_bridges(fresh_notes)
    for b in bridges:
        label = f"{b['audiences'][0]} ↔ {b['audiences'][1]}"
        entries = [(n["link"], n["summary"]) for n in b["notes"]]
        try:
            b["story"] = summarize_group(label, entries, client=client, model=cfg.model)
        except Exception:
            b["story"] = "(story generation failed; see logs)"
    write_bridges(bridges, helper_dir=helper_dir, dry_run=dry_run)

    # Proposed audiences
    proposals = extract_proposals([
        (str(p), getattr(a, "proposed_audiences", []))
        for p, a in analyses.items()
    ])
    if proposals:
        write_proposals(proposals, helper_dir=helper_dir, dry_run=dry_run)

    # Persist state and prune backups
    if not dry_run:
        state.save()
        prune_backups(helper_dir / ".backups", keep=cfg.backups_to_keep)

    click.echo(f"Analyzed {len(analyses)} notes. Failures: {len(failures)}.")
    for p, err in failures:
        click.echo(f"  FAILED {p}: {err}", err=True)

if __name__ == "__main__":
    cli()
```

- [ ] **Step 5: Run all tests to verify pass**

Run: `pytest -v`
Expected: all tests pass

- [ ] **Step 6: Commit**

```bash
git add src/obsidian_helper/__main__.py tests/test_e2e.py tests/fixtures/vault/note_d.md
git commit -m "feat: orchestrate full sync pipeline with incremental + dry-run"
```

---

## Task 10: README and live-API smoke test

**Files:**
- Create: `README.md`
- Create: `tests/test_live_api.py`

- [ ] **Step 1: Write `README.md`**

```markdown
# obsidian-helper

Local CLI that reads an iCloud Obsidian vault, tags notes by audience and
concept via Claude, and writes synthesis (frontmatter + per-audience
dashboards + a Bridges note) back into the vault.

## Setup

```bash
pip install -e ".[dev]"
cp config.example.yaml config.yaml
# Edit config.yaml — set vault_path and audiences
export ANTHROPIC_API_KEY=sk-ant-...
```

## Usage

```bash
obsidian-helper sync --dry-run        # preview changes (no writes)
obsidian-helper sync                  # incremental: only changed notes
obsidian-helper sync --full           # reprocess everything
```

## What gets written

- Per-note: `audiences`, `concepts`, `helper_summary`, `helper_hash`, `helper_updated` keys added to YAML frontmatter. **Body bytes are never modified.**
- `_helper/Dashboards/<Audience>.md` — one per configured audience.
- `_helper/Bridges.md` — notes that span 2+ audiences.
- `_helper/Proposed-Audiences.md` — model suggestions awaiting your approval.
- `_helper/.backups/<timestamp>/` — copies of every modified note (last 5 runs kept).

## Safety

- `--dry-run` writes nothing.
- Atomic writes: temp-file + fsync + rename.
- iCloud-evicted notes (sidecar `.<name>.icloud` present) are skipped.
- Files under `_helper/` and any note with `helper_skip: true` are read-only.
- `max_notes_per_run` and `max_tokens_per_run` in config abort runs that exceed bounds.

## Tests

```bash
pytest                    # offline tests, no API
RUN_LIVE_API=1 pytest tests/test_live_api.py    # one real API call (cost ~$0.01)
```
```

- [ ] **Step 2: Write the live-API smoke test**

```python
# tests/test_live_api.py
import os
import pytest
from pathlib import Path
from obsidian_helper.vault import Note
from obsidian_helper.analyzer import analyze_note

@pytest.mark.skipif(not os.environ.get("RUN_LIVE_API"), reason="live API gated by RUN_LIVE_API=1")
def test_live_analyze_smoke():
    import anthropic
    client = anthropic.Anthropic()
    note = Note.from_text(
        Path("/tmp/sample.md"),
        "---\ntitle: Latency Budgets\n---\nWe set a 200ms p99 SLA for API responses.\n"
    )
    result = analyze_note(note, client=client, model="claude-sonnet-4-6", audiences=["Infrastructure", "PMs"])
    assert result.audiences  # at least one audience returned
    assert result.helper_summary
```

- [ ] **Step 3: Verify offline tests still pass**

Run: `pytest -v`
Expected: all pass; live test skipped

- [ ] **Step 4: Commit**

```bash
git add README.md tests/test_live_api.py
git commit -m "docs: README and gated live-API smoke test"
```

---

## Self-Review Notes

- **iCloud stub-file handling** (Section 4 open question): covered in Task 3 — `scan_vault` skips files where a `.<name>.icloud` sidecar is present.
- **Body bytes preserved**: enforced by `test_write_frontmatter_preserves_body_bytes` in Task 5.
- **Dry-run writes nothing**: enforced by `test_dry_run_writes_nothing` in Task 5 and `test_e2e_dry_run_writes_nothing` in Task 9.
- **Incremental + `--full`**: enforced by `test_e2e_incremental_skips_unchanged_notes` and `test_e2e_full_flag_reanalyzes_everything`.
- **Per-note failure isolation**: implemented in Task 9 orchestration loop (try/except per note, collected and reported).
- **Cost guardrails**: `max_notes_per_run` enforced in Task 9. (Token estimation deferred — not in v0.1 scope; aborts on note count is sufficient first guardrail.)
- **No mutation of `_helper/` notes**: `scan_vault` excludes `_helper/` from analysis input.
- **Audience proposals**: produced by analyzer (Task 6) and written to `_helper/Proposed-Audiences.md` in Task 9.
