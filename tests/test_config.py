import pytest
from pathlib import Path
from obsidian_helper.config import load_config, ConfigError

def test_load_config_happy_path(tmp_path: Path):
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "vault_path: /tmp/v\n"
        "model: claude-sonnet-4-6\n"
        "audiences: [Infra, PM]\n"
    )
    cfg = load_config(cfg_path)
    assert cfg.vault_path == Path("/tmp/v")
    assert cfg.model == "claude-sonnet-4-6"
    assert cfg.audiences == ["Infra", "PM"]
    assert cfg.max_notes_per_run == 200  # default

def test_load_config_missing_required_key(tmp_path: Path):
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text("model: x\n")
    with pytest.raises(ConfigError, match="vault_path"):
        load_config(cfg_path)

def test_load_config_expands_user_path(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("HOME", "/Users/test")
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "vault_path: ~/vault\nmodel: m\naudiences: [A]\n"
    )
    cfg = load_config(cfg_path)
    assert cfg.vault_path == Path("/Users/test/vault")
