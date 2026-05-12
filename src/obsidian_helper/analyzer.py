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
