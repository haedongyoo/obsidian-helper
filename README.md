# obsidian-helper

Local CLI that reads an iCloud Obsidian vault, tags notes by audience and
concept via Claude, and writes synthesis (frontmatter + per-audience
dashboards + a Bridges note) back into the vault.

## Setup

Requires Python 3.11+.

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
