# Configuration Reference

obsidian-helper reads `config.yaml` (or `--config <path>`) at the start of each run. Start by copying `config.example.yaml`:

```bash
cp config.example.yaml config.yaml
```

Then edit the keys below.

---

## Required keys

### `vault_path`

Absolute path to your Obsidian vault root. `~` is expanded.

```yaml
vault_path: ~/Library/Mobile Documents/iCloud~md~obsidian/Documents/MyVault
```

For non-iCloud vaults, point this at any local directory containing `.md` files.

### `model`

The Claude model used for both per-note tagging and group story summarization.

```yaml
model: claude-sonnet-4-6
```

Recommended: `claude-sonnet-4-6` (balanced cost and quality). Use `claude-opus-4-7` for higher-quality synthesis if you need it; use `claude-haiku-4-5` for the cheapest runs.

### `audiences`

The fixed list of audiences each note will be classified against. Order doesn't matter; case is significant.

```yaml
audiences:
  - Infrastructure
  - PMs
  - Compliance
  - Development
  - Portfolio Managers
```

The model will only assign audiences from this list. If it thinks a note doesn't fit any of them, it adds a suggestion to `_helper/Proposed-Audiences.md` for your review — nothing auto-promotes.

To add a new audience, edit this list and run `--full`.

---

## Optional keys (with defaults)

### `max_notes_per_run` (default: `200`)

Hard cap on how many notes will be sent to Claude in a single run. If your incremental queue exceeds this, the run aborts before any API calls — protects against runaway cost when you've added a large folder, deleted the state file, or run `--full` against a vault you've grown.

```yaml
max_notes_per_run: 200
```

When you hit it, either raise the cap or run with a smaller scope.

### `max_tokens_per_run` (default: `1_000_000`)

Reserved for a future token-budget guardrail. Currently advisory only.

```yaml
max_tokens_per_run: 1000000
```

### `backups_to_keep` (default: `5`)

How many run-timestamped backup directories under `_helper/.backups/` to retain. Older ones are auto-pruned after each successful run.

```yaml
backups_to_keep: 5
```

Set to `2` or `3` if disk space matters; set higher for paranoia.

---

## Authentication

Set `ANTHROPIC_API_KEY` in your environment. The script never reads or writes credentials in the vault or config:

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

Or use a per-shell secret manager:

```bash
export ANTHROPIC_API_KEY=$(security find-generic-password -s anthropic-api-key -w)
```

---

## Per-note frontmatter overrides

These keys live in your individual notes (not `config.yaml`):

| Key | Effect |
|---|---|
| `helper_skip: true` | Note is excluded from analysis, dashboards, and bridges. The script never touches it. |

You can also manually override the `audiences` list on any note. The next run will respect your edit (incremental detects the body hash, not the frontmatter hash, so frontmatter-only edits don't trigger re-analysis — but dashboards regenerate from the current frontmatter every run, so your override shows up immediately).

---

## Worked example

A small vault with five audiences, a 50-note budget, and minimal backup retention:

```yaml
vault_path: ~/notes/work
model: claude-sonnet-4-6
audiences:
  - Engineering
  - Product
  - Design
  - Compliance
  - Leadership
max_notes_per_run: 50
max_tokens_per_run: 500000
backups_to_keep: 2
```

A larger setup tuned for one big weekly run:

```yaml
vault_path: /Volumes/External/Vault
model: claude-opus-4-7
audiences:
  - Infrastructure
  - Portfolio Managers
  - PMs
  - Development
  - Compliance
  - Risk
  - Operations
max_notes_per_run: 1000
max_tokens_per_run: 5000000
backups_to_keep: 10
```
