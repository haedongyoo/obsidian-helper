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
