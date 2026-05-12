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
