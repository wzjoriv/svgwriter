from __future__ import annotations

import subprocess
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
    monkeypatch.setattr(gallery.subprocess, "run", _failing)
    ran = gallery._run_example(gallery.GALLERY["math"], tmp_path / "x", {})
    assert ran is False
    err = capsys.readouterr().err
    assert err.count("\n") == 1 and "04_math_and_diagrams" in err and "LaTeX" in err


def test_failing_required_example_still_raises(gallery, monkeypatch, tmp_path):
    monkeypatch.setattr(gallery.subprocess, "run", _failing)
    with pytest.raises(RuntimeError, match="failed"):
        gallery._run_example(gallery.GALLERY["paint"], tmp_path / "x", {})
