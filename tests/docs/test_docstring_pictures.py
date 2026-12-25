"""Every documented object's docstring example that makes a drawing gets a picture in the API reference.

A picture comes under an example when it keeps the drawing in a name (or ends with it); an example that
builds a drawing only as part of an expression (``svg.patterns.hatch(gap=3).get("width")``) shows none.
Objects are resolved from the reference pages' ``automodule``, ``autoclass`` and ``autofunction`` directives.
"""

from __future__ import annotations

import contextlib
import functools
import importlib
import importlib.util
import inspect
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / "docs" / "reference"
PACKAGE = ROOT / "svgwriter"
LIBRARY = PACKAGE / "library"
DIRECTIVE = re.compile(r"^\.\. (automodule|autoclass|autofunction)::\s+(\S+)[ \t]*\n((?:[ \t]+:.*\n)*)", re.M)

QUERIES: dict[str, str] = {
    "svgwriter.ops.interpolate": "its example ends in the TypeError it shows, which stops the block before any picture",
}
"""Documented objects whose examples build a drawing without it being worth a picture, each with the reason,
keyed by the qualified name the reference page documents."""


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


tool = _load(ROOT / "scripts" / "svgwriter_tools" / "_snippets.py", "_svgwriter_snippets_pictures")
PAGES = sorted(REFERENCE.glob("*.md"))


def _documented(page: Path) -> dict[str, Any]:
    """The objects *page* documents, by qualified name, as the docs build resolves them."""
    found: dict[str, Any] = {}
    for kind, target, options in DIRECTIVE.findall(page.read_text(encoding="utf-8")):
        inherited = ":inherited-members:" in options
        excluded = {name.strip() for match in re.findall(r":exclude-members:\s*(.+)", options)
                    for name in match.split(",")}
        if kind == "automodule":
            module = importlib.import_module(target)
            names = getattr(module, "__all__", None) or [
                name for name, value in vars(module).items()
                if not name.startswith("_") and getattr(value, "__module__", None) == target]
            for name in names:
                if name not in excluded:
                    _add(found, f"{target}.{name}", getattr(module, name, None), inherited=inherited)
        else:
            parent, _, name = target.rpartition(".")
            with contextlib.suppress(ImportError):
                _add(found, target, getattr(importlib.import_module(parent), name, None), inherited=inherited,
                     excluded=excluded)
    return found


def _add(found: dict[str, Any], name: str, value: Any, *, inherited: bool = False,
         excluded: set[str] | None = None) -> None:
    if value is None or not (inspect.isroutine(value) or inspect.isclass(value)) or not inspect.getdoc(value):
        return
    found[name] = value
    if not inspect.isclass(value):
        return
    members = dir(value) if inherited else vars(value)
    for member in members:
        if member.startswith("_") or member in (excluded or ()):
            continue
        attribute = inspect.getattr_static(value, member)
        target = attribute.fget if isinstance(attribute, property) else getattr(attribute, "__func__", attribute)
        if callable(target) and inspect.getdoc(target):
            found[f"{name}.{member}"] = target


def _examples(doc: str) -> list[str]:
    """The ``>>>`` blocks of a docstring as code, one per block."""
    blocks: list[str] = []
    current: list[str] = []
    for line in [*inspect.cleandoc(doc).splitlines(), ""]:
        if line.strip():
            if current or line.lstrip().startswith(">>>"):
                current.append(line)
        elif current:
            blocks.append(tool.doctest_source("\n".join(current)))
            current = []
    return blocks


@contextlib.contextmanager
def _watching(made: dict[str, list[Any]]) -> Iterator[None]:
    """Record the library-made elements and documents the examples build, by the block (its compile label).

    An object counts for a block when the block's own code called into the library to get it (a preset, a
    component, a chart, a library shape). Primitives the example builds only to measure, convert or
    serialize them (``svg.rect(0, 0, 4, 3).bbox``) are queries and need no picture.
    """
    import svgwriter as svg

    def watch(cls: type) -> None:
        original = cls.__init__

        @functools.wraps(original)
        def init(self: Any, *args: Any, **kwargs: Any) -> None:
            original(self, *args, **kwargs)
            frame, from_library = sys._getframe(1), False
            while frame is not None and Path(frame.f_code.co_filename).is_relative_to(PACKAGE):
                from_library = from_library or Path(frame.f_code.co_filename).is_relative_to(LIBRARY)
                frame = frame.f_back
            if frame is not None and from_library:
                made.setdefault(frame.f_code.co_filename, []).append(self)

        cls.__init__ = init  # type: ignore[method-assign]
        patched.append((cls, original))

    patched: list[tuple[type, Any]] = []
    watch(svg.Element)
    watch(svg.Document)
    try:
        yield
    finally:
        for cls, original in patched:
            cls.__init__ = original  # type: ignore[method-assign]


def _drawable(value: Any) -> bool:
    import svgwriter as svg

    if isinstance(value, svg.Document):
        return True
    try:
        return value._draws_something()
    except Exception:  # noqa: BLE001 - what cannot be measured makes no picture
        return False


def _unpictured(name: str, value: Any) -> list[str]:
    """What the examples of *value* build as drawings with no picture under their block."""
    blocks = _examples(inspect.getdoc(value) or "")
    if not blocks:
        return []
    made: dict[str, list[Any]] = {}
    with _watching(made):
        shown = tool.render_examples(blocks, name)
    return [f"{name} (example {index + 1}): {blocks[index].splitlines()[-1].strip()}"
            for index in range(len(blocks))
            if index not in shown and any(_drawable(item) for item in made.get(f"{name}[{index}]", []))]


@pytest.mark.parametrize("page", [pytest.param(page, id=page.stem, marks=pytest.mark.xdist_group(f"pictures-{page.stem}"))
                                  for page in PAGES])
def test_examples_that_draw_show_it(page: Path) -> None:
    missing = [line for name, value in _documented(page).items() if name not in QUERIES
               for line in _unpictured(name, value)]
    assert not missing, ("examples that build a drawing without naming it, so the reference shows no picture; "
                         "keep it in a name (`pattern = svg.patterns.hatch(gap=3)`):\n" + "\n".join(missing))


def test_a_named_drawing_gets_a_picture_and_an_unnamed_one_does_not() -> None:
    def pictured(*blocks: str) -> bool:
        made: dict[str, list[Any]] = {}
        with _watching(made):
            shown = tool.render_examples(["import svgwriter as svg", *blocks], "probe")
        return 1 in shown and any(_drawable(item) for item in made.get("probe[1]", []))

    assert pictured("pattern = svg.patterns.hatch(gap=3)\npattern.get('width')")
    assert not pictured("svg.patterns.hatch(gap=3).get('width')")
