from __future__ import annotations

from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"


@pytest.fixture
def installer(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return pytest.importorskip("vecscript_tools._inkscape")


def test_dry_run_writes_nothing(installer, tmp_path: Path) -> None:
    target = tmp_path / "vecscript"
    planned = installer.install(target, dry_run=True)
    assert {path.name for path in planned} >= {"vecscript_extension.py", "vecscript_script.inx"}
    assert not target.exists()


def test_install_copies_every_file(installer, tmp_path: Path) -> None:
    written = installer.install(tmp_path / "vecscript")
    plugin = SCRIPTS.parent / "plugins" / "inkscape"
    assert all(path.is_file() for path in written) and len(written) == len([*plugin.glob("*.inx"), *plugin.glob("*.py")])


def test_target_folder(installer, monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(installer.sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert installer.target_folder() == tmp_path / "inkscape" / "extensions" / "vecscript"
    monkeypatch.setattr(installer.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert installer.target_folder() == tmp_path / "inkscape" / "extensions" / "vecscript"
