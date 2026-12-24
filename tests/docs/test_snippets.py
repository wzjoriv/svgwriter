from __future__ import annotations

import functools
import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
OPTIONAL_EXTRA = "pip install pysvgwriter["
"""Error text of a feature whose optional extra is missing; such blocks are skipped, not failed."""
BROWSER_ONLY = frozenset({"micropip", "js", "pyodide"})
"""Modules only a Pyodide page has; blocks importing them are skipped here (tests/integration/test_pyodide_browser.py
runs them in a browser)."""
GENERATED = ("_build", "tutorial")
"""Docs folders that are not guide pages: the build output and the course pages copied from ``tutorial/``."""


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


tool = _load(ROOT / "scripts" / "svgwriter_tools" / "_snippets.py", "_svgwriter_snippets_run")
PAGES = sorted(
    page for page in [*(ROOT / "docs").rglob("*.md"), ROOT / "README.md"]
    if not set(page.relative_to(ROOT).parts[1:2]) & set(GENERATED) and "_build" not in page.parts
    and tool.BLOCK.search(page.read_text(encoding="utf-8"))
)
GUIDES = [page for page in PAGES if page.parent != ROOT]
"""Pages whose blocks show their outputs in the docs (the README is read on PyPI, without them)."""


def _name(page: Path) -> str:
    return page.relative_to(ROOT).as_posix()


def _params(pages: list[Path]) -> list:
    """One parameter per page, each page's tests on one worker so they share its run."""
    return [pytest.param(page, id=_name(page), marks=pytest.mark.xdist_group(f"snippets-{_name(page)}"))
            for page in pages]


@functools.cache
def _run(page: Path) -> tuple[list[tuple[str, str]], dict[int, Any]]:
    blocks = tool.blocks_of(page.read_text(encoding="utf-8"))
    return blocks, tool.render_blocks([code for _, code in blocks], page.name, check=True, draw=False)


@pytest.mark.parametrize("page", _params(PAGES))
def test_python_blocks_run(page: Path) -> None:
    blocks, cells = _run(page)
    skipped: list[str] = []
    for index, cell in cells.items():
        error = cell.error
        if error is None:
            continue
        if isinstance(error, ImportError) and error.name in BROWSER_ONLY:
            skipped.append(f"block {index}: runs only in the browser ({error.name})")
        elif isinstance(error, ImportError) and OPTIONAL_EXTRA in str(error):
            skipped.append(f"block {index}: {error}")
        else:
            raise AssertionError(f"block {index} of {page.name} failed: {error!r}\n{blocks[index][1]}") from error
    if skipped:
        pytest.skip("; ".join(skipped))


@pytest.mark.parametrize("page", _params(GUIDES))
def test_drawing_blocks_end_with_what_they_show(page: Path) -> None:
    """A block that draws ends as a notebook cell that shows it: ``doc``, ``doc.show()``, ``svg.show(a, b)``.

    A fragment that draws nothing worth showing says so on its fence: ```` ```python no-picture ````.
    """
    blocks, cells = _run(page)
    silent = [f"block {index} of {_name(page)} draws {', '.join(f'`{name}`' if name else 'a drawing' for name in cell.unshown)} "
              f"but does not show it; end it with the drawing (such as `doc`) or a show() call, or mark it "
              f"```python {tool.NO_PICTURE}:\n{blocks[index][1]}"
              for index, cell in cells.items()
              if cell.unshown and tool.NO_PICTURE not in blocks[index][0].split()]
    assert not silent, "\n\n".join(silent)


def test_a_block_shows_what_a_notebook_cell_would() -> None:
    cells = tool.render_blocks([
        "import svgwriter as svg\nprint('before')\nsvg.circle(0, 0, 5).show()\nprint('after')\n3 * 7",
        "doc = svg.Document(20, 20)\ndoc.rect(0, 0, 5, 5)",
        "doc",
        "doc.view_box;",
    ], "test", check=True)
    assert [output.kind for output in cells[0].outputs] == ["text", "svg", "text", "text"]
    assert [output.value for output in cells[0].outputs if output.kind == "text"] == ["before", "after", "21"]
    assert cells[1].unshown == ["doc"] and cells[1].outputs[0].kind == "svg"
    assert not cells[2].unshown and cells[2].outputs[0].kind == "svg"
    assert not cells[3].outputs


def test_a_failing_block_keeps_its_error() -> None:
    cells = tool.render_blocks(["x = 1", "1 / 0", "x"], "test")
    assert isinstance(cells[1].error, ZeroDivisionError) and not cells[1].outputs
    assert cells[2].outputs == [tool.Output("text", "1")]


def test_top_level_await() -> None:
    cells = tool.render_blocks(["import asyncio\nawait asyncio.sleep(0)\nawait asyncio.sleep(0, 'done')"], "test")
    assert cells[0].outputs == [tool.Output("text", "'done'")]


def test_a_value_with_only_a_png_shows_it() -> None:
    cells = tool.render_blocks([
        "import svgwriter as svg\nframe = svg.Document(4, 3).snapshot(0)\nclass Shot:\n"
        "    def _repr_png_(self):\n        return frame.export('png')\nShot()"], "test")
    picture = cells[0].outputs[0]
    assert picture.kind == "svg" and 'width="4" height="3"' in picture.value and "image/png;base64," in picture.value


def test_flushed_prints_stay_one_output() -> None:
    cells = tool.render_blocks(["print('a', flush=True)\nprint('b', flush=True)"], "test")
    assert cells[0].outputs == [tool.Output("text", "a\nb")]


def test_fence_words_come_with_each_block() -> None:
    text = "```python\na = 1\n```\n\n```python no-picture\nb = 2\n```\n"
    assert tool.blocks_of(text) == [("", "a = 1\n"), ("no-picture", "b = 2\n")]


def test_a_saved_path_shows_nothing() -> None:
    cells = tool.render_blocks(["import svgwriter as svg\nprint('saved')\nsvg.Document(10, 10).save('a.svg')"], "test")
    assert cells[0].outputs == [tool.Output("text", "saved")]


def test_a_check_without_drawing_finds_the_same_blocks() -> None:
    blocks = ["import svgwriter as svg\ndoc = svg.Document(20, 20)\ndoc.rect(0, 0, 5, 5)", "doc.circle(5, 5, 2)\ndoc",
              "print('hi')\ndoc.show()"]
    cells = tool.render_blocks(blocks, "test", check=True, draw=False)
    assert [cell.unshown for cell in cells.values()] == [["doc"], [], []]
    assert cells[2].outputs == [tool.Output("text", "hi")]
