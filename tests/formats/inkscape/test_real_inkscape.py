"""The Inkscape extensions run by Inkscape itself (CI's weekly ``tools`` job); test_extension.py covers the scripts alone."""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter._internal._platform import find_executable

ROOT = Path(__file__).resolve().parents[3]
PLUGIN = ROOT / "plugins" / "inkscape"
DRAWING = Path(__file__).parent / "data" / "drawing.svg"
TIMEOUT = 300
ANGLE = 30.0
TOLERANCE = 1e-3
EFFECT = "org.svgwriter.script.noprefs"
BUNDLED_PYTHON = {"win32": ("python.exe",), "darwin": ("../Resources/bin/python3",)}
"""Inkscape's own Python, relative to the ``inkscape`` executable, where it ships one."""

pytestmark = pytest.mark.tool("inkscape")


@pytest.fixture
def setup(tmp_path: Path) -> dict[str, str]:
    """A fresh Inkscape profile with the extensions installed, and an environment that finds this svgwriter.

    Inkscape's Python must not see this checkout (it lacks svgwriter's dependencies), so ``PYTHONPATH`` reaches
    only the Python that ``SVGWRITER_PYTHON`` names.
    """
    profile = tmp_path / "profile"
    target = profile / "extensions" / "svgwriter"
    target.mkdir(parents=True)
    for path in [*PLUGIN.glob("*.py"), *PLUGIN.glob("*.inx")]:
        shutil.copy2(path, target)
    if sys.platform == "win32":
        launcher = tmp_path / "svgwriter-python.bat"
        launcher.write_text(f'@set "PYTHONPATH={ROOT}"\n@"{sys.executable}" %*\n', encoding="utf-8")
    else:
        launcher = tmp_path / "svgwriter-python"
        launcher.write_text(f'#!/bin/sh\nPYTHONPATH="{ROOT}" exec "{sys.executable}" "$@"\n', encoding="utf-8")
        launcher.chmod(0o755)
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "SVGWRITER_RELAUNCHED"}}
    env.update(INKSCAPE_PROFILE_DIR=str(profile), SVGWRITER_PYTHON=str(launcher), PYTHONDONTWRITEBYTECODE="1")
    return env


def _rotated_like_svgwriter(path: Path) -> bool:
    """Whether the ``box`` of *path* is the drawing's box turned by :data:`ANGLE` about its Inkscape rotation center."""
    expected = svg.Document.open(DRAWING)["box"].rotate(ANGLE).matrix
    found = svg.Document.open(path)["box"].matrix
    return math.isclose(math.degrees(math.atan2(found.b, found.a)), ANGLE) and all(
        math.isclose(a, b, abs_tol=TOLERANCE) for a, b in zip(found.to_tuple(), expected.to_tuple(), strict=True))


def _inkscape_python() -> Path | None:
    executable = find_executable("inkscape")
    if executable is None:
        return None
    for relative in BUNDLED_PYTHON.get(sys.platform, ()):
        candidate = (Path(executable).parent / relative).resolve()
        if candidate.is_file():
            return candidate
    return None


def test_inkscape_lists_the_effects(setup: dict[str, str]) -> None:
    done = subprocess.run([find_executable("inkscape") or "inkscape", "--action-list"], capture_output=True,
                          env=setup, check=False, timeout=TIMEOUT)
    listed = done.stdout.decode("utf-8", "replace")
    for name in ("script", "export", "theme", "icon"):
        assert f"org.svgwriter.{name}" in listed, listed[-2000:]


def test_inkscapes_python_hands_over_to_svgwriters(setup: dict[str, str], tmp_path: Path) -> None:
    python = _inkscape_python()
    if python is None:
        pytest.skip("this Inkscape runs extensions with the system Python, not one of its own")
    script = Path(setup["INKSCAPE_PROFILE_DIR"]) / "extensions" / "svgwriter" / "svgwriter_script.py"
    done = subprocess.run([str(python), str(script), "--code=doc['box'].rotate(30)", str(DRAWING)],
                          capture_output=True, env=setup, cwd=tmp_path, check=False, timeout=TIMEOUT)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    result = tmp_path / "result.svg"
    result.write_bytes(done.stdout)
    assert _rotated_like_svgwriter(result)


@pytest.mark.skipif(not sys.platform.startswith("linux") or not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")),
                    reason="Inkscape runs effects only with its window; needs a Linux display (xvfb-run in CI)")
def test_inkscape_runs_the_effect_end_to_end(setup: dict[str, str], tmp_path: Path) -> None:
    result = tmp_path / "result.svg"
    actions = f"select-by-id:box;{EFFECT};export-filename:{result};export-plain-svg;export-do"
    done = subprocess.run([find_executable("inkscape") or "inkscape", "--with-gui", "--batch-process",
                           f"--actions={actions}", str(DRAWING)], capture_output=True, env=setup, cwd=tmp_path,
                          check=False, timeout=TIMEOUT)
    assert result.is_file(), done.stderr.decode("utf-8", "replace")[-4000:]
    assert _rotated_like_svgwriter(result)
