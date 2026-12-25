"""
Sphinx extension: under each Python block, what a notebook shows for it; under each docstring example that
draws something, the picture it draws.

The outputs come from ``scripts/vecscript_tools/_snippets.py``: guide pages' blocks are run once when the build
starts, as cells of one notebook (printed text, ``show()`` pictures, the value of a last bare expression), and
each documented object's examples (``>>>`` blocks) when its page is read.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

from docutils import nodes
from sphinx import addnodes

ROOT = Path(__file__).resolve().parents[2]
FOLDER = "_snippets"
ALT = "What the code above draws"
OUTPUT_CLASS = "snippet-output"
MIN_SIDE = 160
MAX_ZOOM = 6
_SIZE = re.compile(r'<svg\s[^>]*?\bwidth="([\d.]+)(?:px)?"[^>]*?\bheight="([\d.]+)(?:px)?"')
_TOOL: list[ModuleType] = []


def _tool() -> ModuleType:
    """The snippet renderer, loaded by path so the docs build needs none of the developer tools' dependencies."""
    if not _TOOL:
        path = ROOT / "scripts" / "vecscript_tools" / "_snippets.py"
        spec = importlib.util.spec_from_file_location("_vecscript_snippets", path)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        _TOOL.append(module)
    return _TOOL[0]


def _render(app: Any) -> None:
    app.env.snippet_images = _tool().write_images(Path(app.srcdir) / FOLDER)


def _size(svg: str) -> tuple[float, float] | None:
    match = _SIZE.search(svg)
    return (float(match[1]), float(match[2])) if match else None


def _zoom(sizes: list[tuple[float, float] | None]) -> float:
    """One zoom for every picture under a block, so their sizes compare: small drawings reach ``MIN_SIDE`` px.

    The largest picture decides, capped at ``MAX_ZOOM`` (vector, so zoomed pictures stay sharp).
    """
    longest = max((max(size) for size in sizes if size), default=0.0)
    if longest <= 0 or longest >= MIN_SIDE:
        return 1.0
    return min(MIN_SIDE / longest, MAX_ZOOM)


def _figure(app: Any, names: list[str]) -> Any:
    """The pictures as ``<img>``; those that react to the pointer inline, as images do not get pointer events."""
    tool = _tool()
    figure = nodes.figure(classes=["snippet-result"])
    svgs = [(Path(app.srcdir) / FOLDER / name).read_text(encoding="utf-8") for name in names]
    sizes = [_size(svg) for svg in svgs]
    zoom = _zoom(sizes)
    for name, svg, size in zip(names, svgs, sizes, strict=True):
        width = round(size[0] * zoom) if size and zoom > 1 else None
        if tool.is_interactive(svg):
            markup = tool.inline_markup(svg, ALT)
            if width:
                markup = markup.replace("<svg", f'<svg style="width: {width}px; height: auto"', 1)
            html = f'<div class="snippet-inline">{markup}</div>'
            figure += nodes.raw("", html, format="html")
        else:
            options = {"width": f"{width}px"} if width else {}
            figure += nodes.image(uri=f"/{FOLDER}/{name}", alt=ALT, **options)
    return figure


def _text(text: str) -> Any:
    """Printed text or a value under a block, set like a notebook cell's output."""
    return nodes.literal_block(text, text, language="none", classes=[OUTPUT_CLASS])


def _outputs(app: Any, outputs: list[Any]) -> list[Any]:
    """A block's outputs in order: each run of pictures one figure (side by side), each text one block."""
    placed: list[Any] = []
    pictures: list[str] = []
    for kind, value in [*outputs, ("text", None)]:
        if kind == "svg":
            pictures.append(value)
            continue
        if pictures:
            placed.append(_figure(app, pictures))
            pictures = []
        if value is not None:
            placed.append(_text(value))
    return placed


def _after(block: Any, *placed: Any) -> None:
    at = block.parent.index(block) + 1
    for offset, node in enumerate(placed):
        block.parent.insert(at + offset, node)


def _guide_blocks(app: Any, doctree: Any) -> None:
    found = getattr(app.env, "snippet_images", {}).get(app.env.docname, {})
    blocks = [node for node in doctree.findall(nodes.literal_block) if node.get("language") == "python"]
    for index, block in enumerate(blocks):
        if found.get(index):
            _after(block, *_outputs(app, found[index]))


def _docstring_examples(app: Any, doctree: Any) -> None:
    """Each documented object's ``>>>`` examples, run together, with pictures under those that draw."""
    tool = _tool()
    groups: dict[int, list[Any]] = {}
    for block in doctree.findall(nodes.doctest_block):
        owner = next((node for node in _ancestors(block) if isinstance(node, addnodes.desc)), None)
        groups.setdefault(id(owner), []).append(block)
    out = Path(app.srcdir) / FOLDER
    out.mkdir(parents=True, exist_ok=True)
    slug = app.env.docname.replace("/", "-")
    for number, blocks in enumerate(groups.values()):
        sources = [tool.doctest_source(block.astext()) for block in blocks]
        for index, pictures in tool.render_examples(sources, app.env.docname).items():
            names = []
            for count, picture in enumerate(pictures):
                name = f"api-{slug}-{number}-{index}-{count}.svg"
                (out / name).write_text(picture, encoding="utf-8")
                names.append(name)
            _after(blocks[index], _figure(app, names))


def _ancestors(node: Any) -> Any:
    while node is not None:
        node = node.parent
        yield node


def _attach(app: Any, doctree: Any) -> None:
    _guide_blocks(app, doctree)
    _docstring_examples(app, doctree)


def setup(app: Any) -> dict[str, Any]:
    app.connect("builder-inited", _render)
    app.connect("doctree-read", _attach, priority=400)
    return {"parallel_read_safe": False, "env_version": 3}
