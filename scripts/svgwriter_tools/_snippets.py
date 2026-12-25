"""
What the docs' code snippets show: each page's Python blocks are run in order, as cells of one notebook, and
each block gets what a notebook shows under the cell (printed text, the pictures ``show()`` draws, the value
of a last bare expression), placed under the block by the docs build.

Docstring examples (``>>>`` blocks) print their own expected output, so they get pictures only: of each
drawing a block makes, changes or saves.
"""

from __future__ import annotations

import ast
import asyncio
import base64
import contextlib
import inspect
import io
import os
import pprint
import re
import struct
import tempfile
import warnings
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path, PurePath
from typing import Any, Literal, NamedTuple

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
OUTPUT = DOCS / "_snippets"
GENERATED = ("_build", "tutorial")
"""Docs folders that are not guide pages: the build output, and the course pages copied from ``tutorial/``
(they show the lessons' own pictures)."""
BLOCK = re.compile(r"```python([^\n]*)\n(.*?)```", re.S)
"""A Python block of a page: the words after ``python`` on its fence line, and its code."""
NO_PICTURE = "no-picture"
"""Fence word of a block that draws nothing worth showing, as it is a fragment or only writes files
(```` ```python no-picture ````). Every other block that draws ends with something a notebook shows."""
SAVES = re.compile(r"\.(save|write|to_file)\(")
SHOWN = "__shown__"
"""List the values of a docstring example's bare expressions are kept in."""
CANVAS_PAD = 0.08
"""Margin around a shared frame, as a share of its larger side."""
MAX_PICTURES = 4
"""Most pictures shown under one docstring example (the last ones it draws)."""
MAX_OUTPUTS = 12
"""Most outputs shown under one guide block: the first ones, as a loop of ``show()`` calls can make many."""
MAX_TEXT_LINES = 40
"""Most lines of text shown in one output; the rest is cut."""
PPRINT_WIDTH = 100
"""Line width a last bare expression's value is pretty-printed to, as a notebook does."""
INTERACTIVE = re.compile(
    r":hover|:active|:focus|<a[\s>]|begin=\"[^\"]*(?:click|dblclick|mouse\w+|focus\w*|activate)")
"""What marks a picture as responding to the pointer: a pseudo-class rule, a link, or event-based timing."""
SAMPLE = ROOT / "tests" / "formats" / "export" / "data" / "sample.excalidraw"
AWAIT = ast.PyCF_ALLOW_TOP_LEVEL_AWAIT
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
FOOTAGE = "footage.mp4"
"""A clip some pages' examples read; written into the scratch folder when a block names it."""


class Output(NamedTuple):
    """One thing shown under a block, as a notebook shows it under a cell."""

    kind: Literal["svg", "text"]
    value: str


@dataclass
class Cell:
    """What running one block gave: its outputs in order, and what the snippet tests check."""

    outputs: list[Output] = field(default_factory=list)
    unshown: list[str] = field(default_factory=list)
    """Drawings the block makes or changes but does not show (by name), worked out with ``check``.

    A block shows its drawings when it calls ``show()`` or ends with a document (such as ``doc`` or
    ``doc.snapshot(1)``), and a drawing when its last bare expression is that drawing or one holding it."""
    error: BaseException | None = None


def pages() -> list[Path]:
    """Docs pages with Python blocks."""
    return sorted(page for page in DOCS.rglob("*.md")
                  if page.relative_to(DOCS).parts[0] not in GENERATED and "_build" not in page.parts
                  and BLOCK.search(page.read_text(encoding="utf-8")))


def blocks_of(text: str) -> list[tuple[str, str]]:
    """The Python blocks of a page's *text*: each block's fence words (after ``python``) and its code."""
    return [(words.strip(), code) for words, code in BLOCK.findall(text)]


def render_page(page: Path, *, check: bool = False) -> dict[int, Cell]:
    """What each block of *page* shows, run in order in one namespace as cells of a notebook, by block index.

    *check* also works out the drawings each block leaves unshown (:attr:`Cell.unshown`), which the docs
    build does not need.
    """
    return render_blocks([code for _, code in blocks_of(page.read_text(encoding="utf-8"))], page.name,
                         check=check)


def render_blocks(blocks: list[str], label: str, *, check: bool = False,
                  draw: bool = True) -> dict[int, Cell]:
    """What each of *blocks* shows when run in order in one namespace as cells of a notebook, by index.

    A cell's outputs are its printed text and the pictures ``show()`` draws, in the order they come, then the
    value of a last bare expression: its picture, or its text when it has none (None shows nothing). A block
    that fails (an optional extra missing, say) shows nothing and keeps the error. *draw* False leaves the
    pictures and the last value out of the outputs, for runs that only check the blocks (it saves most of
    the time).
    """
    from svgwriter._internal._pictured import REDIRECT

    namespace: dict[str, Any] = {"__name__": "__docs__"}
    last: dict[int, str] = {}
    cells: dict[int, Cell] = {}
    with _sandbox(blocks), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for index, block in enumerate(blocks):
            cell = cells[index] = Cell()
            printed = _Printed(cell, draw)
            token = REDIRECT.set(printed.picture)
            try:
                with contextlib.redirect_stdout(printed):
                    value, shows = _run(block, f"{label}[{index}]", namespace)
                    printed.close_text()
            except Exception as error:  # noqa: BLE001 - kept on the cell; the snippet tests report it
                cells[index] = Cell(error=error)
                continue
            finally:
                REDIRECT.reset(token)
            if shows and draw:
                _show_value(cell, value)
            cell.outputs = cell.outputs[:MAX_OUTPUTS]
            if check:
                drawn = _drawn(block, namespace, [], last, _markup, saves=False)
                kept = [(name, item) for name, item, _ in drawn if not _inside_shown(item, drawn)]
                if not printed.pictures and not (shows and _is_document(value)):
                    cell.unshown = [name for name, item in kept if not (shows and _holds(value, item))]
    return cells


def render_examples(blocks: list[str], label: str) -> dict[int, list[str]]:
    """The SVGs under each of a docstring's example *blocks* (run in order in one namespace) that draws.

    A block that makes, changes or saves several drawings gets each of them, side by side; loose elements
    share one frame so moves and sizes compare. Blocks that fail get no picture.
    """
    namespace: dict[str, Any] = {"__name__": "__docs__"}
    shown: dict[int, list[str]] = {}
    last: dict[int, str] = {}
    with _sandbox(blocks), warnings.catch_warnings(), contextlib.redirect_stdout(io.StringIO()):
        warnings.simplefilter("ignore")
        for index, block in enumerate(blocks):
            namespace[SHOWN] = []
            try:
                exec(compile(_keeping_shown_values(block), f"{label}[{index}]", "exec"), namespace)
            except Exception:  # noqa: BLE001 - see the docstring
                continue
            drawn = _drawn(block, namespace, namespace[SHOWN], last)
            kept = [(value, picture) for _, value, picture in drawn if not _inside_shown(value, drawn)]
            if kept:
                shown[index] = _on_one_canvas(kept[-MAX_PICTURES:])
    return shown


def doctest_source(text: str) -> str:
    """The code of a doctest block: its ``>>>`` and ``...`` lines without prompts (expected output dropped)."""
    lines = []
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith((">>> ", "... ")) or stripped in (">>>", "..."):
            lines.append(stripped[4:])
    return "\n".join(lines)


def is_interactive(svg: str) -> bool:
    """Whether *svg* reacts to the pointer (hover rules, click-started animation, links).

    Browsers draw an ``<img>`` SVG as a still picture without pointer events, so these pictures have to be
    embedded in the page instead; see ``inline_markup``.
    """
    return INTERACTIVE.search(svg) is not None


def inline_markup(svg: str, label: str) -> str:
    """*svg* ready to sit in an HTML page: a picture role and *label* for assistive tools.

    Ids and theme role classes already carry a prefix unique to the drawing (the notebook output the
    pictures come from sees to it), so several inline pictures on one page do not restyle each other.
    """
    from html import escape

    return re.sub(r"<svg", f'<svg role="img" aria-label="{escape(label, quote=True)}"', svg, count=1)


def image_name(page: Path, index: int, number: int = 0) -> str:
    """The file name of picture *number* of block *index* on *page*."""
    slug = page.relative_to(DOCS).with_suffix("").as_posix().replace("/", "-")
    return f"{slug}-{index}-{number}.svg"


def write_images(out: Path = OUTPUT) -> dict[str, dict[int, list[Output]]]:
    """Render every page's outputs, writing pictures into *out*; returns each block's outputs, by page.

    Pages are keyed by their path relative to docs; a picture output's value is its file name in *out*.
    """
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.svg"):
        old.unlink()
    found: dict[str, dict[int, list[Output]]] = {}
    for page in pages():
        for index, cell in render_page(page).items():
            outputs, number = [], 0
            for output in cell.outputs:
                if output.kind == "svg":
                    name = image_name(page, index, number)
                    (out / name).write_text(output.value, encoding="utf-8")
                    output, number = Output("svg", name), number + 1
                outputs.append(output)
            if outputs:
                found.setdefault(page.relative_to(DOCS).with_suffix("").as_posix(), {})[index] = outputs
    return found


class _Printed(io.StringIO):
    """A block's standard output, cut into text outputs wherever ``show()`` puts a picture in between."""

    def __init__(self, cell: Cell, draw: bool) -> None:
        super().__init__()
        self.cell = cell
        self.draw = draw
        self.pictures = 0

    def close_text(self) -> None:
        """The text printed since the last picture, as one output."""
        text = self.getvalue()
        if text.strip():
            self.cell.outputs.append(Output("text", _cut(text.rstrip("\n"))))
        self.seek(0)
        self.truncate()

    def picture(self, document: Any) -> None:
        """The viewer every ``show()`` gets while the block runs."""
        self.close_text()
        self.pictures += 1
        if not self.draw:
            return
        picture = _picture(document)
        if picture is not None:
            self.cell.outputs.append(Output("svg", picture))


def _run(block: str, label: str, namespace: dict[str, Any]) -> tuple[Any, bool]:
    """Run *block* in *namespace*, awaiting at the top level as notebooks do.

    Returns the value of its last statement and whether a notebook shows it (a bare expression not ending
    in ``;``).
    """
    tree = ast.parse(block)
    tail = tree.body[-1] if tree.body else None
    shows = isinstance(tail, ast.Expr) and not _silenced(block, tail)
    if shows:
        tree.body.pop()
    _await(eval(compile(tree, label, "exec", flags=AWAIT), namespace))
    if not shows:
        return None, False
    code = compile(ast.Expression(tail.value), label, "eval", flags=AWAIT)
    value = eval(code, namespace)
    if code.co_flags & inspect.CO_COROUTINE:
        value = _await(value)
    return value, True


def _await(result: Any) -> Any:
    return asyncio.run(result) if inspect.iscoroutine(result) else result


def _silenced(block: str, tail: ast.stmt) -> bool:
    """Whether the last statement ends in ``;``, which keeps a notebook from showing its value."""
    line = block.splitlines()[tail.end_lineno - 1]
    return line[tail.end_col_offset:].lstrip().startswith(";")


def _show_value(cell: Cell, value: Any) -> None:
    """Show a last expression's *value* as a notebook does: its picture, else its text.

    None shows nothing, and neither does a file path: the value of a last ``doc.save(...)`` is not what a
    guide means to show.
    """
    if value is None or isinstance(value, PurePath):
        return
    picture = _repr_svg(value)
    if picture is not None:
        cell.outputs.append(Output("svg", picture))
    else:
        cell.outputs.append(Output("text", _cut(pprint.pformat(value, width=PPRINT_WIDTH))))


def _repr_svg(value: Any) -> str | None:
    """The picture a notebook shows for *value* as SVG: its ``_repr_svg_``, else its ``_repr_png_`` inside an
    ``<svg>`` of its size; None when it has neither."""
    if isinstance(value, type):
        return None
    try:
        if callable(getattr(value, "_repr_svg_", None)) and (svg := value._repr_svg_()) is not None:
            return svg
        if callable(getattr(value, "_repr_png_", None)) and (png := value._repr_png_()) is not None:
            return _png_picture(png)
    except Exception:  # noqa: BLE001 - an object that cannot be drawn shows its text instead
        return None
    return None


def _png_picture(png: bytes) -> str | None:
    """*png* as an ``<svg>`` of its pixel size holding it, or None when it is not a PNG."""
    if png[:len(PNG_SIGNATURE)] != PNG_SIGNATURE:
        return None
    width, height = struct.unpack(">II", png[16:24])
    data = base64.b64encode(png).decode("ascii")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}"><image width="{width}" height="{height}" '
            f'href="data:image/png;base64,{data}"/></svg>')


def _cut(text: str) -> str:
    lines = text.splitlines()
    return text if len(lines) <= MAX_TEXT_LINES else "\n".join([*lines[:MAX_TEXT_LINES], "..."])


def _drawn(block: str, namespace: dict[str, Any], values: list[Any], last: dict[int, str],
           draw: Callable[[Any], str | None] | None = None, *, saves: bool = True) -> list[tuple[str, Any, str]]:
    """The drawings *block* made, changed or saved, among the names it uses and *values*: name, value, SVG.

    *last* holds each drawing's previous SVG, so one the block left alone does not count, unless the block
    saves files and *saves* is true. *values* have no name (an empty one). *draw* stands in for the notebook
    picture when only changes matter (``_markup``).
    """
    draw = draw or _picture
    saves = saves and bool(SAVES.search(block))
    drawn: list[tuple[str, Any, str]] = []
    named = [(name, namespace.get(name)) for name in reversed(_names(block))]
    for name, value in [*named, *(("", value) for value in values)]:
        picture = draw(value)
        if picture is not None and all(picture != seen for _, _, seen in drawn) and \
                (saves or last.get(id(value)) != picture):
            last[id(value)] = picture
            drawn.append((name, value, picture))
    return drawn


def _is_document(value: Any) -> bool:
    import svgwriter as svg

    return isinstance(value, svg.Document)


def _holds(shown: Any, value: Any) -> bool:
    """Whether the picture of *shown* has *value* in it: it is *value*, or a document or element holding it."""
    import svgwriter as svg

    if shown is value:
        return True
    if isinstance(value, svg.Document):
        return shown is value.root
    if not isinstance(value, svg.Element) or not isinstance(shown, (svg.Document, svg.Element)):
        return False
    holder = shown.root if isinstance(shown, svg.Document) else shown
    return value.root is holder or any(item is value for item in holder.iter())


def _names(block: str) -> list[str]:
    """Names a block assigns or uses, in order of their last appearance."""
    try:
        tree = ast.parse(block)
    except SyntaxError:
        return []
    seen = [node.id for node in ast.walk(tree) if isinstance(node, ast.Name)]
    return list(dict.fromkeys(reversed(seen)))


def _picture(value: Any) -> str | None:
    """The SVG a notebook would show for *value* when it is a document, element, path data or library object
    that pictures itself (a 3D view or mesh), else None."""
    import svgwriter as svg
    from svgwriter._internal._pictured import Pictured

    if not (isinstance(value, (svg.Document, svg.Element, svg.PathData))
            or isinstance(value, Pictured) and type(value).__module__.startswith("svgwriter.library")):
        return None
    shown: Any = value
    try:
        return shown._repr_svg_()
    except Exception:  # noqa: BLE001 - a snippet object that cannot be drawn just gets no picture
        return None


def _markup(value: Any) -> str | None:
    """The SVG markup of a document, or of an element that draws something, else None.

    It changes when the drawing does, at a fraction of the cost of the notebook picture (:func:`_picture`).
    """
    import svgwriter as svg

    try:
        if isinstance(value, svg.Document) or (isinstance(value, svg.Element) and value._draws_something()):
            return value.to_string(xml_declaration=False)
    except Exception:  # noqa: BLE001 - as for _picture
        return None
    return None


def _on_one_canvas(drawn: list[tuple[Any, str]]) -> list[str]:
    """Several loose elements drawn in one shared frame (their joint bounds), so moves and sizes compare.

    Documents, and a single picture, keep their own frame.
    """
    import svgwriter as svg

    if len(drawn) < 2 or not all(isinstance(value, svg.Element) and value.tag != "svg" for value, _ in drawn):
        return [picture for _, picture in drawn]
    try:
        boxes = [value.bbox for value, _ in drawn]
    except Exception:  # noqa: BLE001 - elements without bounds keep their own frames
        boxes = [None]
    if any(box is None or box.empty for box in boxes):
        return [picture for _, picture in drawn]
    left, top = min(box.x for box in boxes), min(box.y for box in boxes)
    right, bottom = max(box.x + box.width for box in boxes), max(box.y + box.height for box in boxes)
    pad = max(right - left, bottom - top) * CANVAS_PAD
    width, height = right - left + 2 * pad, bottom - top + 2 * pad
    pictures = []
    for value, _ in drawn:
        doc = svg.Document(width=width, height=height, view_box=(left - pad, top - pad, width, height))
        doc.add(value.clone())
        pictures.append(doc._repr_svg_())
    return pictures


def _inside_shown(value: Any, drawn: list[tuple[str, Any, str]]) -> bool:
    """Whether *value* is an element inside another drawing shown for the same block (so already visible)."""
    import svgwriter as svg

    if not isinstance(value, svg.Element):
        return False
    root = value.root
    for _, other, _ in drawn:
        if not isinstance(other, (svg.Document, svg.Element)):
            continue
        holder = other.root if isinstance(other, svg.Document) else other
        if other is not value and holder is not value and (holder is root or value in holder.iter()):
            return True
    return False


def _keeping_shown_values(block: str) -> str:
    """*block* with each top-level bare expression also kept in ``__shown__``, so drawings it shows count."""
    try:
        tree = ast.parse(block)
    except SyntaxError:
        return block
    for position, statement in enumerate(tree.body):
        if isinstance(statement, ast.Expr) and not isinstance(statement.value, ast.Constant):
            keep = ast.Attribute(ast.Name(SHOWN, ast.Load()), "append", ast.Load())
            tree.body[position] = ast.Expr(ast.Call(keep, [statement.value], []))
    ast.fix_missing_locations(tree)
    return ast.unparse(tree)


@contextlib.contextmanager
def _sandbox(blocks: list[str]) -> Iterator[Path]:
    """A scratch working directory with the sample files *blocks* read, headless so ``show()`` opens nothing,
    and an in-memory clipboard so copy and paste examples leave the real one alone."""
    from svgwriter.tools.clipboard._backends import MemoryBackend, using

    with tempfile.TemporaryDirectory(prefix="snippets-") as work, using(MemoryBackend()):
        here = Path.cwd()
        headless = os.environ.get("SVGWRITER_HEADLESS")
        (Path(work) / "sketch.excalidraw").write_bytes(SAMPLE.read_bytes())
        if any(FOOTAGE in block for block in blocks):
            _write_footage(Path(work) / FOOTAGE)
        os.chdir(work)
        os.environ["SVGWRITER_HEADLESS"] = "1"
        try:
            yield Path(work)
        finally:
            os.chdir(here)
            if headless is None:
                os.environ.pop("SVGWRITER_HEADLESS", None)
            else:
                os.environ["SVGWRITER_HEADLESS"] = headless


def _write_footage(path: Path) -> None:
    """A one-second clip, when this machine can write video (the blocks reading it fail otherwise)."""
    import svgwriter as svg

    doc = svg.Document(64, 36)
    doc.rect(0, 0, 64, 36, fill="steelblue")
    with contextlib.suppress(Exception):
        doc.save(path, duration=1)
