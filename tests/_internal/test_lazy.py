from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from svgwriter._internal._lazy import lazy_numpy, lazy_skia

pytestmark = pytest.mark.pure

ROOT = Path(__file__).resolve().parents[2]
BLOCKED_RUN = """
import tests._no_native
import svgwriter as svg

doc = svg.Document(120, 60, theme="dark")
doc.add(svg.HStack(svg.rect(0, 0, 20, 10).as_role("box"), svg.circle(0, 0, 5), gap=4))
doc.text("Hello", x=10, y=50)
assert "<text" in doc.to_string() and doc._repr_svg_()
assert svg.Color("oklch(0.7 0.1 200)").mix("red").to("srgb")
found = svg.capabilities()
assert not found["skia"].available and not found["harfbuzz"].available
try:
    svg.ops.union(svg.rect(0, 0, 4, 4), svg.rect(2, 2, 4, 4))
except ImportError as error:
    print(error)
import sys
print("skia" in sys.modules)
"""


def test_a_document_builds_and_serializes_without_skia() -> None:
    environment = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, "-c", BLOCKED_RUN], capture_output=True, text=True, cwd=ROOT,
                          env=environment, check=False)
    assert done.returncode == 0, done.stderr
    error, loaded = done.stdout.strip().splitlines()
    assert error.startswith("path geometry needs skia") and "pip install skia-python" in error
    assert loaded == "False"


def test_a_loaded_module_is_returned_as_is() -> None:
    import numpy

    assert lazy_numpy({}) is numpy


def test_a_missing_module_names_the_action_and_the_install_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(sys.modules, "skia", raising=False)
    monkeypatch.setitem(sys.modules, "skia", None)
    space: dict[str, object] = {}
    space["skia"] = lazy_skia(space, "raster output")
    with pytest.raises(ImportError, match=r"^raster output needs skia .*pip install skia-python"):
        space["skia"].Path  # type: ignore[attr-defined]  # noqa: B018
