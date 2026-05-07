import pytest
from pathlib import Path

@pytest.fixture
def fixture_vault(tmp_path: Path) -> Path:
    """Copy the synthetic vault under tests/fixtures/vault/ into a tmp dir."""
    import shutil
    src = Path(__file__).parent / "fixtures" / "vault"
    dst = tmp_path / "vault"
    if src.exists():
        shutil.copytree(src, dst)
    else:
        dst.mkdir()
    return dst
