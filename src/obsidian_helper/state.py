from __future__ import annotations
import json
from dataclasses import dataclass, field
from pathlib import Path

@dataclass
class State:
    path: Path
    hashes: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> "State":
        try:
            data = json.loads(Path(path).read_text())
            hashes = data.get("hashes", {}) if isinstance(data, dict) else {}
        except (FileNotFoundError, json.JSONDecodeError):
            hashes = {}
        return cls(path=Path(path), hashes=hashes)

    def is_changed(self, note_path: Path, content_hash: str) -> bool:
        return self.hashes.get(str(note_path)) != content_hash

    def mark_processed(self, note_path: Path, content_hash: str) -> None:
        self.hashes[str(note_path)] = content_hash

    def save(self) -> None:
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps({"hashes": self.hashes}, indent=2, sort_keys=True))
        tmp.replace(self.path)
