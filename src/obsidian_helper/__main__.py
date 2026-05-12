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
        write_frontmatter(n, new_keys=new_keys, dry_run=dry_run, backups_dir=backups_dir, vault_root=cfg.vault_path)
        if not dry_run:
            # Store the hash of the post-write content so the next run sees it as unchanged.
            post_write_note = Note.from_text(n.path, n.path.read_text(encoding="utf-8"))
            state.mark_processed(n.path, post_write_note.content_hash)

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
