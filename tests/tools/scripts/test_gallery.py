from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"


@pytest.fixture
def gallery(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return pytest.importorskip("svgwriter_tools._gallery")


def _failing(*_args, **_kwargs):
    return subprocess.CompletedProcess([], 1, "", "no LaTeX")


def test_math_example_is_optional(gallery):
    assert gallery.GALLERY["math"].optional == "LaTeX"
    assert not gallery.GALLERY["paint"].optional


def test_failing_optional_example_is_skipped_with_a_one_line_note(gallery, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(gallery, "_run_tree", _failing)
    ran = gallery._run_example(gallery.GALLERY["math"], tmp_path / "x", {})
    assert ran is False
    err = capsys.readouterr().err
    assert err.count("\n") == 1 and "04_math_and_diagrams" in err and "LaTeX" in err


def test_failing_required_example_still_raises(gallery, monkeypatch, tmp_path):
    monkeypatch.setattr(gallery, "_run_tree", _failing)
    with pytest.raises(RuntimeError, match="failed"):
        gallery._run_example(gallery.GALLERY["paint"], tmp_path / "x", {})


def test_every_picture_is_a_file_its_lesson_saves(gallery):
    tutorial = SCRIPTS.parent / "tutorial"
    for name, picture in gallery.GALLERY.items():
        scripts = list((tutorial / picture.example).glob("*.py"))
        assert scripts, f"{name}: no lesson script in {picture.example}"
        if picture.file:
            source = "".join(script.read_text(encoding="utf-8") for script in scripts)
            assert f'"{picture.file}"' in source, f"{name}: {picture.example} does not save {picture.file}"


@pytest.mark.slow
def test_a_hanging_example_is_stopped_with_its_children(gallery, monkeypatch, tmp_path):
    monkeypatch.setattr(gallery, "EXAMPLE_TIMEOUT", 2)
    code = "import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); time.sleep(60)"
    with pytest.raises(subprocess.TimeoutExpired):
        gallery._run_tree([sys.executable, "-c", code], tmp_path, dict(os.environ))
