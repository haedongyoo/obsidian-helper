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
