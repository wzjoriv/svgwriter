from __future__ import annotations

from collections.abc import Iterator

import pytest

from svgwriter._internal._backend import select


@pytest.fixture
def fresh() -> Iterator[None]:
    """No backend chosen yet, and automatic selection again afterward."""
    select(None)
    yield
    select(None)
