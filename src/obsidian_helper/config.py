from dataclasses import dataclass, field
from pathlib import Path
import yaml

class ConfigError(ValueError):
    pass

@dataclass
class Config:
    vault_path: Path
    model: str
    audiences: list[str]
    max_notes_per_run: int = 200
    max_tokens_per_run: int = 1_000_000
    backups_to_keep: int = 5

def load_config(path: Path) -> Config:
    raw = yaml.safe_load(Path(path).read_text())
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: top-level must be a mapping")
    for required in ("vault_path", "model", "audiences"):
        if required not in raw:
            raise ConfigError(f"{path}: missing required key '{required}'")
    return Config(
        vault_path=Path(raw["vault_path"]).expanduser(),
        model=raw["model"],
        audiences=list(raw["audiences"]),
        max_notes_per_run=int(raw.get("max_notes_per_run", 200)),
        max_tokens_per_run=int(raw.get("max_tokens_per_run", 1_000_000)),
        backups_to_keep=int(raw.get("backups_to_keep", 5)),
    )
