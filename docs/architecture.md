# Architecture

A short tour of how obsidian-helper is built and why. Aimed at someone who needs to extend or debug it.

---

## Pipeline at a glance

```
config.yaml
    │
    ▼
[scan_vault]──▶ List[Note]               (read-only filesystem walk)
    │
    ▼
[State.is_changed]──▶ List[Note]         (filter to changed notes; --full bypasses)
    │
    ▼
[analyze_note] x N ──▶ Dict[Path, NoteAnalysis]   (Claude API; per-note try/except)
    │
    ▼
[write_frontmatter] x N                  (atomic, body-preserving, backed up)
    │
    ▼
re-read notes from disk                  (frontmatter changed)
    │
    ├──▶ [dashboard_data]──▶[summarize_group]──▶[write_dashboard]   per audience
    │
    ├──▶ [compute_bridges]──▶[summarize_group]──▶[write_bridges]
    │
    └──▶ [extract_proposals]──▶[write_proposals]
    │
    ▼
[State.save] + [prune_backups]
```

A single `obsidian-helper sync` run is one pass through this pipeline. There is no daemon, no watcher, no parallelism.

---

## Module map

```
src/obsidian_helper/
├── __main__.py        CLI entrypoint (Click). Wires the pipeline. Owns the run lifecycle.
├── config.py          load_config(path) → Config dataclass. Validates required keys.
├── vault.py           scan_vault(root) → list[Note]. parse_frontmatter, Note. Read-only.
├── state.py           State.load / is_changed / mark_processed / save. JSON-backed.
├── analyzer.py        analyze_note(note, client, ...) → NoteAnalysis. summarize_group(...) → str.
├── synthesizer.py     compute_bridges, dashboard_data, extract_proposals. Pure logic, no I/O.
├── writer.py          write_frontmatter, write_dashboard, write_bridges, write_proposals,
│                      make_backup, prune_backups. The only mutator.
└── prompts/
    ├── tag_note.md    Per-note tagging prompt template
    └── group_story.md Audience/bridge synthesis prompt template
```

**One responsibility per module.** This is the most important architectural choice:

- `vault.py` is the only module that reads the filesystem.
- `writer.py` is the only module that mutates it.
- `analyzer.py` is the only module that talks to Claude.
- `synthesizer.py` does pure transformations on already-tagged notes — no I/O, no network. It is fully unit-testable.
- `__main__.py` orchestrates. It contains no domain logic of its own; it just sequences calls.

The payoff: swapping the LLM provider only changes `analyzer.py`. Changing the dashboard format only changes `writer.py` + `synthesizer.py`. Adding a watcher trigger only changes `__main__.py`.

---

## Key design decisions

### Frontmatter is the source of truth, not a derived view

Per-note YAML frontmatter holds the canonical `audiences`, `concepts`, and `helper_summary`. Dashboards and Bridges are *views* over this data — generated fresh on each run. If you manually edit `audiences:` on a note, the next dashboard regen reflects your edit.

This means: the synthesis layer (dashboards, bridges) is stateless beyond what's in the vault. Delete `_helper/` entirely and the next run rebuilds it from frontmatter.

### Body bytes are preserved exactly

The writer splits each note into `(frontmatter_text, body)` via the same regex used by the reader, mutates only the frontmatter, then concatenates `f"---\n{new_fm}---\n{body}"` and writes atomically. The body string is sliced from the original via `re.match.group(2)` and is never re-encoded or normalized.

Enforced by `test_write_frontmatter_preserves_body_bytes` — em-dashes, code spans, multi-byte UTF-8 all round-trip exactly.

### Atomic, backed-up writes

Every vault mutation goes through `_atomic_write`:

1. Write to `<path>.tmp` in the same directory
2. `flush()` + `os.fsync()`
3. `os.replace(tmp, path)` (atomic on POSIX)

Before any note mutation, `make_backup` copies the original to `_helper/.backups/<run-timestamp>/<vault-relative-path>` using `shutil.copy2` (preserves mtime). The vault-relative path means notes with the same name in different folders don't collide in backups.

A crash between backup and write leaves the vault file unchanged (the orphan `.tmp` is the only artifact).

### iCloud eviction handling

When iCloud offloads a file, it replaces `note.md` with a hidden sidecar `.note.md.icloud`. Reading the original would trigger a download — which can be slow, fail, or partially succeed.

`scan_vault` walks with `sorted(rglob("*"))`. Dot-files sort first, so sidecars are encountered before their originals. Each sidecar adds the original's path to a `seen_evicted` set. When the scanner reaches the original (if it's even there), it's skipped.

There's also a defensive `_is_icloud_stub_present` check that re-verifies the sidecar at note-read time — belt-and-suspenders for cases where iteration order isn't guaranteed.

Test coverage: `test_scan_skips_icloud_stubs` with a real `.note_c.md.icloud` fixture.

### Incremental sync via post-write hash

The state file (`<vault>/.obsidian-helper-state.json`) records `{path: sha256(text)}` for each processed note. On the next run, `state.is_changed` compares against the current on-disk hash.

The subtle bit: the hash recorded must be the **post-write** hash, not the pre-write one. After `write_frontmatter` runs, the file content has changed (new audiences/concepts injected). If we recorded the pre-write hash, the next scan would compute a different hash and incorrectly re-analyze the note.

`__main__.py` re-reads the file via `Note.from_text(p, p.read_text(...))` immediately after writing, and stores that hash.

`--full` bypasses `is_changed` entirely.

### Dependency-injected LLM client

`analyze_note` and `summarize_group` accept a `client` parameter rather than constructing their own `Anthropic()` instance. `__main__.build_client()` is the production constructor; tests monkeypatch it to inject a `FakeClient` that returns canned responses.

This means the entire test suite runs offline, with no API keys, no network, no flakiness — and one optional smoke test (`tests/test_live_api.py`, gated by `RUN_LIVE_API=1`) hits the real API.

### Per-note failure isolation

A 5xx, a malformed JSON response, or a rate-limit on one note doesn't abort the run. The orchestration loop wraps each `analyze_note` call in `try/except`, collects failures into a list, and prints them at the end. The next incremental run will retry only the failed notes (their hashes weren't recorded, so they're still "changed").

Within `analyze_note` itself, there's an inner retry loop (3 attempts, exponential backoff) for transient failures.

### Cost guardrails

`max_notes_per_run` is checked *before* any API calls. If the incremental queue exceeds it, the run aborts with exit code 2. This protects against:

- A misconfigured `vault_path` that points at a much larger folder than expected
- A deleted state file that turns the next run into a full reprocess
- A `--full` against a vault that's grown since last review

### Dry-run discipline

`--dry-run` writes nothing — no files, no directories, no state updates. Each writer function checks `dry_run` before any mkdir or atomic_write. The `test_dry_run_does_not_create_directories` regression test enforces this for the dashboard/bridges/proposals writers.

For the dashboard/bridges synthesis to have data to work with under `--dry-run`, the orchestration patches `Note.frontmatter` in memory (since the on-disk file isn't updated). This in-memory mutation is contained to the synthesis pass and has no filesystem side effects.

---

## Data shapes

### `Note` (vault.py)

```python
@dataclass
class Note:
    path: Path
    text: str            # full file contents
    frontmatter: dict    # parsed YAML, {} if none
    body: str            # everything after the closing ---
    content_hash: str    # sha256 of text
```

### `NoteAnalysis` (analyzer.py)

```python
@dataclass
class NoteAnalysis:
    audiences: list[str]
    audience_confidence: dict[str, float]
    concepts: list[str]
    helper_summary: str
    proposed_audiences: list[dict]   # [{"name": str, "rationale": str}]
```

### Bridge (synthesizer.py)

```python
{
    "audiences": ["Infra", "PMs"],     # always 2, sorted
    "story": "...",                    # filled by orchestration via summarize_group
    "notes": [
        {"link": "note_a", "summary": "..."},
        {"link": "note_b", "summary": "..."},
    ]
}
```

`compute_bridges(notes, min_notes=2)` returns one bridge per pair-of-audiences-shared-by-≥2-notes.

---

## Testing strategy

| Layer | What's tested | How |
|---|---|---|
| `config.py` | YAML loading, validation, `~` expansion | Real temp files |
| `vault.py` | Scan, parse, hash, all skip rules | Synthetic 5-file fixture vault under `tests/fixtures/vault/` |
| `state.py` | Round-trip, missing file, corrupt JSON | Real temp files |
| `writer.py` | Body byte preservation, atomic crash safety, dry-run no-side-effects, backup nesting, BOM handling, non-dict FM | Property-style + crash-injection via monkeypatch |
| `analyzer.py` | Response parsing, prompt construction, prose-around-JSON | `FakeClient` returning recorded responses |
| `synthesizer.py` | Bridge dedup, dashboard grouping, proposal aggregation | In-memory `Note` objects |
| `__main__.py` (e2e) | Full pipeline, dry-run, incremental, `--full` | `FakeClient` + the real fixture vault |
| Live API | One real Claude call against a synthetic note | Skipped unless `RUN_LIVE_API=1` |

37 offline tests run in ~0.1s. The live test costs about a cent.

---

## Where to extend

| Want to... | Edit... |
|---|---|
| Use a different LLM provider | `analyzer.py` — change `client.messages.create(...)` |
| Add a new auto-generated file | Add a function to `writer.py` + a synthesis function in `synthesizer.py` + a call in `__main__.py` |
| Tune the tagging or synthesis prompts | `src/obsidian_helper/prompts/*.md` (no code changes needed) |
| Add a watcher trigger (auto-run on save) | `__main__.py` — add a new `watch` Click command |
| Track additional per-note metadata | `NoteAnalysis` dataclass + `tag_note.md` schema + `__main__.py` `new_keys` dict |
| Run on a schedule | macOS launchd plist that calls `obsidian-helper sync` |
