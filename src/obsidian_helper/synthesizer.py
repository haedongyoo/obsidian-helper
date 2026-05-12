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
