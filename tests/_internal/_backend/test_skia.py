from __future__ import annotations

import sys

import pytest

from svgwriter._internal._backend import BACKENDS

pytestmark = pytest.mark.pure


def test_without_skia_the_error_names_the_action_and_the_install_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "skia", None)
    with pytest.raises(ImportError, match=r"^raster output needs skia .*pip install skia-python"):
        BACKENDS.get("skia").load("raster output")
