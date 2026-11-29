"""``svg.types`` exports every input alias and overloaded methods show each form to type checkers."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import textwrap
import typing
from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.model.elements._behavior._measure import Measurement
from svgwriter.model.transform.matrix import Matrix

ALIASES = {
    "AngleLike", "Clock", "ColorLike", "Coordinates", "EaseLike", "LayoutLength", "LayoutMeasure", "LengthLike", "MarkerOrient",
    "PaddingLike", "PathDataLike", "Pivot", "PointLike", "PointsLike", "RepeatCount", "StopSpec", "StyleLike",
    "TrackLike", "TracksLike", "TransformLike", "ViewBoxLike",
}


def test_types_exports_every_alias():
    assert set(svg.types.__all__) == ALIASES
    assert "types" in svg.__all__
    for name in ALIASES:
        assert getattr(svg.types, name) is not None


@pytest.mark.parametrize("name", sorted(ALIASES))
def test_aliases_live_only_in_types(name):
    import svgwriter.model.attributes
    import svgwriter.model.color
    import svgwriter.model.elements

    for module in (svg, svgwriter.model.attributes, svgwriter.model.color, svgwriter.model.elements):
        assert name not in getattr(module, "__all__", ())


def test_point_alias_covers_point():
    assert svg.Point in typing.get_args(svg.types.PointLike)


@pytest.mark.skipif(sys.version_info < (3, 11), reason="typing.get_overloads needs Python 3.11")
@pytest.mark.parametrize(("func", "count"), [
    (Measurement.contains, 3),
    (Matrix.__matmul__, 3),
])
def test_overloads_registered(func, count):
    assert len(typing.get_overloads(func)) == count


REVEAL = """
import numpy as np
import svgwriter as svg

r = svg.rect(0, 0, 10, 10)
reveal_type(r.contains(1, 2))
reveal_type(r.contains((1, 2)))
reveal_type(r.contains(np.zeros((3, 2))))
p: svg.types.PointLike = (1.0, 2.0)
reveal_type(svg.Matrix.translate(1, 2) @ p)
"""


def _pyright() -> str | None:
    found = shutil.which("pyright", path=str(Path(sys.executable).parent))
    return found or shutil.which("pyright")


@pytest.mark.skipif(_pyright() is None, reason="pyright not installed")
def test_editors_see_each_form(tmp_path):
    check = tmp_path / "reveal.py"
    check.write_text(textwrap.dedent(REVEAL), encoding="utf-8")
    root = Path(svg.__file__).resolve().parent.parent
    (tmp_path / "pyrightconfig.json").write_text(json.dumps({
        "extraPaths": [str(root)], "pythonVersion": f"{sys.version_info[0]}.{sys.version_info[1]}",
    }), encoding="utf-8")
    result = subprocess.run(
        [_pyright(), "--outputjson", "--pythonpath", sys.executable, str(check)],
        capture_output=True, text=True, cwd=tmp_path, timeout=300,
    )
    report = json.loads(result.stdout)
    revealed = [d["message"] for d in report["generalDiagnostics"] if "Type of" in d["message"]]
    assert len(revealed) == 4, report["generalDiagnostics"]
    assert '"bool"' in revealed[0]
    assert '"bool"' in revealed[1]
    assert "ndarray" in revealed[2]
    assert '"Point"' in revealed[3]
