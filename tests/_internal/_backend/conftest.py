from __future__ import annotations

from collections.abc import Iterator

import pytest

from vecscript._internal._backend import active, select
from vecscript._internal._backend._canvaskit import install
from vecscript._internal._presets import FONTS
from vecscript._internal._typography._bundled import BUNDLED_FAMILY
from vecscript.ops.typeface import _bundled_typeface


def _reread_bundled() -> None:
    """Have the bundled family read its files again, into faces of the backend now selected."""
    FONTS._builtins()
    FONTS.builtins[BUNDLED_FAMILY] = _bundled_typeface()
    FONTS._changed()


@pytest.fixture
def fresh() -> Iterator[None]:
    """No backend chosen yet, and automatic selection again afterward."""
    select(None)
    yield
    select(None)


@pytest.fixture
def canvaskit() -> Iterator[object]:
    """The CanvasKit backend in use, over a skia-backed stand-in for CanvasKit; skia again afterward."""
    from .skia_adapter import SkiaAdapter

    adapter = SkiaAdapter()
    install(adapter)
    select("canvaskit")
    _reread_bundled()
    yield adapter
    select(None)
    install(None)
    _reread_bundled()


@pytest.fixture(params=["skia", "canvaskit"])
def backend(request: pytest.FixtureRequest) -> Iterator[str]:
    """Each backend in turn, CanvasKit over the skia-backed stand-in."""
    if request.param == "canvaskit":
        request.getfixturevalue("canvaskit")
    yield request.param


@pytest.fixture
def namespace(backend: str) -> object:
    """The ``sk`` namespace of :func:`backend`."""
    return active("drawing")
