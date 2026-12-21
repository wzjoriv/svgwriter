from __future__ import annotations

from collections.abc import Iterator

import pytest

from svgwriter._internal._backend import active, select
from svgwriter._internal._backend._canvaskit import install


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
    yield adapter
    select(None)
    install(None)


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
