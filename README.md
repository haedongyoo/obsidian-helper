# obsidian-helper

A local CLI that scans your Obsidian vault, asks Claude to tag each note by **audience** and **concept**, and writes the synthesis back into the vault as YAML frontmatter, per-audience dashboards, and a cross-audience "Bridges" note.

It answers questions like: *"which of my notes matter to both Infra and Compliance?"*, *"what's the throughline across everything I've written for PMs this quarter?"*, *"which notes bridge two roles I usually keep separate?"*

The vault stays the source of truth. The script never edits note bodies — it only touches frontmatter and writes a few auto-generated files under `_helper/`.

---

## Setup

Requires Python 3.11+.

```bash
git clone <this-repo> obsidian-helper
cd obsidian-helper
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp config.example.yaml config.yaml
# Edit config.yaml — set vault_path and audiences (see docs/configuration.md)

export ANTHROPIC_API_KEY=sk-ant-...
```

For the iCloud Obsidian path, the default is usually:
```
~/Library/Mobile Documents/iCloud~md~obsidian/Documents/<YourVaultName>
```

---

## Usage

```bash
obsidian-helper sync --dry-run   # preview: no writes, prints what would change
obsidian-helper sync             # incremental: only re-analyzes changed notes
obsidian-helper sync --full      # ignore state, reprocess every note
```

**Always run `--dry-run` first** on a new vault. The first run can be slow and costly proportional to your vault size.

To override the config file location:
```bash
obsidian-helper sync --config /path/to/other-config.yaml
```

---

## What gets written to your vault

### Per-note frontmatter

Each analyzed note gets these keys merged into its YAML frontmatter:

```yaml
---
# your existing keys are preserved
title: My Note
tags: [hand-written]

# added by obsidian-helper
audiences: [Infrastructure, PMs]
audience_confidence: {Infrastructure: 0.9, PMs: 0.6}
concepts: [latency-budget, slo, vendor-risk]
helper_summary: "Defines latency SLOs that infra owns and PMs depend on for quarterly planning."
helper_hash: "sha256:abc123..."
helper_updated: 2026-05-06
---
```

The note body (everything below the closing `---`) is preserved byte-for-byte. A property-based test enforces this.

### Auto-generated files under `_helper/`

| Path | Contents |
|---|---|
| `_helper/Dashboards/<Audience>.md` | One per audience. Top-of-file LLM synthesis ("what's the story") + a Dataview query that lists all notes tagged with that audience. |
| `_helper/Bridges.md` | Pairs of audiences with 2+ notes in common, each with a short LLM synthesis explaining the throughline. |
| `_helper/Proposed-Audiences.md` | Audiences the model thinks fit notes that don't match your configured list. You decide whether to promote them to `config.yaml`. |
| `_helper/.backups/<YYYY-MM-DD-HHMM>/` | Copies of every note touched in that run. The newest 5 runs are kept; older ones auto-pruned. |

Everything in `_helper/` is regenerated on each run. Don't edit those files by hand — your edits will be overwritten.

### State file

`<vault_root>/.obsidian-helper-state.json` tracks per-note hashes so incremental runs only re-analyze notes whose body changed. If you delete it, the next run is a full refresh.

---

## How to skip a note

Add `helper_skip: true` to a note's frontmatter and obsidian-helper will leave it alone — no analysis, no frontmatter changes, no inclusion in dashboards or bridges.

```yaml
---
helper_skip: true
---
This note is private / WIP / intentionally untagged.
```

---

## Safety guarantees

- `--dry-run` writes nothing — no files, no directories, no state updates.
- Every write is atomic: temp-file → fsync → rename. A crash mid-write leaves the original untouched.
- Every modified note is backed up to `_helper/.backups/<run-timestamp>/` before being changed. Last 5 runs are retained.
- Note bodies are byte-preserved. Only the YAML frontmatter block is edited.
- iCloud-evicted notes (sidecar `.<name>.icloud` present) are skipped — never accidentally downloaded or partially read.
- Files under `_helper/` and any note with `helper_skip: true` are read-only.
- `max_notes_per_run` and `max_tokens_per_run` in the config abort runs that would exceed your bounds.

---

## Tests

```bash
pytest                    # offline: 37 tests, no API calls
RUN_LIVE_API=1 pytest tests/test_live_api.py    # one real API call (~$0.01)
```

---

## Documentation

- **[docs/configuration.md](docs/configuration.md)** — every config key, defaults, and tuning notes
- **[docs/architecture.md](docs/architecture.md)** — module map, data flow, design decisions
- **[docs/superpowers/plans/2026-05-06-obsidian-helper.md](docs/superpowers/plans/2026-05-06-obsidian-helper.md)** — the original implementation plan

---

## Troubleshooting

**"ERROR: N notes to analyze exceeds max_notes_per_run=200"**
Either bump `max_notes_per_run` in config, or split the work — run with `--full` against a subset, then run the rest the next day. The cap exists so a misconfigured vault path doesn't burn through your API budget.

**Dashboards exist but are empty**
The Dataview query inside each dashboard reads from the per-note `audiences` frontmatter. If you have the [Dataview plugin](https://github.com/blacksmithgu/obsidian-dataview) disabled in Obsidian, you'll see the literal code block instead of a table. Enable Dataview in Obsidian Settings → Community plugins.

**A note isn't being analyzed**
Check that:
1. It's not under `_helper/`.
2. It doesn't have `helper_skip: true` in frontmatter.
3. Its iCloud sidecar (`.<name>.icloud`) doesn't exist (it's been evicted from local disk).
4. Its `helper_hash` in frontmatter doesn't already match the current content (incremental skip — use `--full` to force).

**The model proposed a new audience but it never shows up in dashboards**
Proposed audiences are written to `_helper/Proposed-Audiences.md` for your review. To activate one, add it to your `config.yaml` `audiences:` list — the next run will pick it up.

**API rate-limit / 5xx errors during a run**
Each note is retried up to 3 times with exponential backoff. If a note still fails, it's logged at the end of the run and skipped — the rest of the vault completes. Re-run `obsidian-helper sync` (without `--full`) to retry only the failed notes.

**Backup directories pile up**
The `backups_to_keep` config (default 5) controls retention. Older backup runs are auto-pruned after each successful run. Lower it to 2-3 if disk space matters.
