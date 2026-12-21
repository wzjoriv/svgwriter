from __future__ import annotations

import io
import tokenize
from pathlib import Path

import pytest

from svgwriter._internal._backend import NAMES
from svgwriter._internal._backend._canvaskit._namespace import PROVIDED_NAMES

PACKAGE = Path(__file__).resolve().parents[3] / "svgwriter"


def _read_names() -> set[str]:
    """Every ``X`` read as ``sk.X`` in svgwriter's sources."""
    found: set[str] = set()
    for path in PACKAGE.rglob("*.py"):
        tokens = list(tokenize.generate_tokens(io.StringIO(path.read_text(encoding="utf-8")).readline))
        for before, name, dot, attribute in zip(tokens, tokens[1:], tokens[2:], tokens[3:], strict=False):
            if name.string == "sk" and dot.string == "." and before.string != "." and attribute.type == tokenize.NAME:
                found.add(attribute.string)
    return found


def test_the_names_list_every_name_the_sources_read() -> None:
    read = _read_names()
    assert read == NAMES, f"unlisted: {sorted(read - NAMES)}, unused: {sorted(NAMES - read)}"


@pytest.mark.parametrize("name", sorted(NAMES))
def test_skia_provides_each_name(name: str) -> None:
    import skia

    assert hasattr(skia, name)


@pytest.mark.parametrize("name", sorted(PROVIDED_NAMES))
def test_each_backend_provides_each_name_canvaskit_stands_in_for(namespace: object, name: str) -> None:
    assert getattr(namespace, name) is not None


@pytest.mark.parametrize("name", sorted(NAMES - PROVIDED_NAMES))
def test_canvaskit_names_the_action_for_the_rest(canvaskit: object, name: str) -> None:
    from svgwriter._internal._backend import lazy_backend

    space: dict[str, object] = {}
    space["sk"] = lazy_backend(space, "raster output")
    with pytest.raises(ImportError, match=rf"^raster output needs skia's {name}, which is not supported through "
                                          "CanvasKit yet$"):
        getattr(space["sk"], name)
