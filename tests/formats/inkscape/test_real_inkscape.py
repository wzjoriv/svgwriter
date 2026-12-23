"""The Inkscape extensions run by Inkscape itself (CI's weekly ``tools`` job); test_extension.py covers the scripts alone.

The end-to-end test runs the effect the way ``inkscape --actions`` does without ``--with-gui``: Inkscape 1.4 then
hands the effect the document alone (no desktop, so no selection), reads its parameters from the preferences, and
prints anything the script writes to standard error. With a window (``--with-gui --batch-process``) the same output
opens a modal message box that nobody can close under xvfb, so Inkscape waits forever. Inkscape 1.3 cannot run effects
without a window at all: its execution environment dereferences the missing desktop.
"""

from __future__ import annotations

import math
import os
import re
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
TIMEOUT = 90
CODE = "doc['box'].rotate(30)"
DOCUMENT_EFFECTS = (1, 4)
"""The first Inkscape version that runs effects without a window."""
VERSION_RE = re.compile(r"Inkscape (\d+)\.(\d+)")
PREFERENCES = """<?xml version="1.0" encoding="UTF-8"?>
<inkscape xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" version="1">
  <group id="extensions" org.svgwriter.script.code="{code}" python-interpreter="{python}"/>
</inkscape>
"""
"""Preferences holding the effect's parameters, which a document-only effect reads instead of a dialog."""
ANGLE = 30.0
TOLERANCE = 1e-3
LOG = "python-calls.log"
"""Where the ``SVGWRITER_PYTHON`` launcher records each run, beside the profile."""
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
        launcher.write_text(f'@echo %* >> "{tmp_path / LOG}"\n@set "PYTHONPATH={ROOT}"\n@"{sys.executable}" %*\n',
                            encoding="utf-8")
    else:
        launcher = tmp_path / "svgwriter-python"
        launcher.write_text(f'#!/bin/sh\necho "$@" >> "{tmp_path / LOG}"\nPYTHONPATH="{ROOT}" exec "{sys.executable}" "$@"\n',
                            encoding="utf-8")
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


def _version() -> tuple[int, int] | None:
    done = subprocess.run([find_executable("inkscape") or "inkscape", "--version"], capture_output=True, check=False,
                          timeout=TIMEOUT)
    found = VERSION_RE.search(done.stdout.decode("utf-8", "replace"))
    return (int(found.group(1)), int(found.group(2))) if found else None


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


@pytest.mark.skipif(sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")),
                    reason="Inkscape registers effects only when it can open a display; on Linux use xvfb-run")
def test_inkscape_runs_the_effect_end_to_end(setup: dict[str, str], tmp_path: Path) -> None:
    version = _version()
    if version is None or version < DOCUMENT_EFFECTS:
        pytest.skip(f"Inkscape {version} runs effects only in its window; {DOCUMENT_EFFECTS} and later run them alone")
    profile = Path(setup["INKSCAPE_PROFILE_DIR"])
    (profile / "preferences.xml").write_text(PREFERENCES.format(code=CODE.replace("'", "&apos;"),
                                                                python=setup["SVGWRITER_PYTHON"]), encoding="utf-8")
    result = tmp_path / "result.svg"
    actions = f"{EFFECT};export-filename:{result};export-plain-svg;export-do"
    done = subprocess.run([find_executable("inkscape") or "inkscape", f"--actions={actions}", str(DRAWING)],
                          capture_output=True, env=setup, cwd=tmp_path, check=False, timeout=TIMEOUT)
    log = tmp_path / LOG
    report = (f"exit {done.returncode}; python runs: {log.read_text() if log.is_file() else 'none'}\n"
              f"{done.stderr.decode('utf-8', 'replace')[-4000:]}")
    assert result.is_file(), report
    assert _rotated_like_svgwriter(result), report
