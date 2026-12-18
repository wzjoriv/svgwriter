"""
Plain text and Markdown in: lines and blocks as ``<text>`` elements in one group.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .._constants import MARKDOWN_RE, PRIORITY_FALLBACK
from .._format import Format
from .._sniff import code_lines, text_head
from ._constants import (
    BODY_SIZE,
    BULLET,
    BULLET_RE,
    HEADING_RE,
    HEADING_SIZES,
    INDENT_PER_LEVEL,
    INLINE_RE,
    INLINE_SPAN_RE,
    LINE_HEIGHT,
    MARGIN,
    NUMBERED_RE,
    QUOTE_RE,
    SANS,
    SPACES_PER_LEVEL,
)

if TYPE_CHECKING:
    from ...document import Document
    from ...model.elements.core import Element
    from ...model.elements.structure import Group

__all__ = ["Figure", "Line", "read_markdown", "read_text", "stack"]


@dataclass(frozen=True)
class Line:
    """One laid-out line of styled text.

    Attributes
    ----------
    runs : tuple of object
        Strings and ``<tspan>`` runs, in reading order; empty for a blank line.
    size : float
        Font size that sets the line's advance, in user units.
    indent : float
        Left offset in user units.
    style : Mapping of str to object
        Presentation attributes for the ``<text>``.
    role : str, optional
        Theme role of the ``<text>`` (``"body"``, ``"heading.1"``, ...), so the document's theme
        styles it. Defaults to None.

    Examples
    --------
    >>> Line(("hi",)).size
    16.0
    """

    runs: tuple[object, ...]
    size: float = BODY_SIZE
    indent: float = 0.0
    style: Mapping[str, object] = field(default_factory=dict)
    role: str | None = None


@dataclass(frozen=True)
class Figure:
    """A block (a picture or a shape) taking *height* in the text flow.

    Attributes
    ----------
    height : float
        Vertical space the block takes, in user units.
    make : Callable[[float], Element]
        Builds the element with its top edge at the given y.

    Examples
    --------
    >>> from svgwriter.model.elements.shapes import Rect
    >>> Figure(10, lambda y: Rect(0, y, 10, 10)).make(5).get("y")
    5
    """

    height: float
    make: Callable[[float], Element]


def stack(blocks: Iterable[Line | Figure], gap: float = 0.0) -> Group:
    """Lines and figures stacked top to bottom in one sans-serif group.

    Parameters
    ----------
    blocks : iterable of Line or Figure
        The flow, in reading order. Blank lines advance without drawing.
    gap : float, optional
        Space left above each figure, in user units. Defaults to 0.

    Returns
    -------
    Group
        One ``<text>`` per line with text and one element per figure.

    Examples
    --------
    >>> group = stack([Line(("a",)), Line(()), Line(("b",))])
    >>> [round(t.get("y"), 1) for t in group]
    [22.4, 67.2]
    """
    from ...model.elements.structure import Group
    from ...model.elements.text import Text

    group = Group(font_family=SANS, font_size=BODY_SIZE)
    y = 0.0
    for block in blocks:
        if isinstance(block, Figure):
            y += gap
            group.add(block.make(y))
            y += block.height
            continue
        y += block.size * LINE_HEIGHT
        if any(str(getattr(run, "text_content", run)).strip() for run in block.runs):
            text = group.add(Text(*block.runs, x=block.indent, y=y, **block.style))  # type: ignore[arg-type]
            if block.role:
                text.as_role(block.role)
    return group


def _document(group: Group) -> Document:
    from ...document import Document

    doc = Document()
    doc.add(group)
    return doc.fit_to_content(padding=MARGIN)


def read_text(data: bytes) -> Document:
    """A plain-text file as one ``<text>`` per line (spaces kept), stacked in a group.

    Parameters
    ----------
    data : bytes
        UTF-8 text (a BOM is ignored).

    Returns
    -------
    Document
        The lines in a sans-serif 16-unit font, sized to fit.

    Examples
    --------
    >>> doc = read_text(b"first line\\nsecond line")
    >>> [line.text_content for line in doc[0]]
    ['first line', 'second line']
    """
    from ...model.elements.structure import Group
    from ...model.elements.text import Text

    group = Group(font_family=SANS, font_size=BODY_SIZE)
    y = BODY_SIZE
    for line in data.decode("utf-8-sig").splitlines():
        if line.strip():
            group.add(Text(line, x=0, y=y, xml_space="preserve"))
        y += BODY_SIZE * LINE_HEIGHT
    return _document(group)


def _plain(text: str) -> str:
    """Markdown inline markup removed (code, emphasis, links keep their text)."""
    return INLINE_RE.sub(lambda m: next(g for g in m.groups() if g is not None), text)


def _runs(text: str) -> list[object]:
    """``**bold**`` spans as bold ``<tspan>`` runs, links as ``link``-role runs, the rest as plain strings."""
    from ...model.elements.text import TSpan

    parts: list[object] = []
    position = 0
    for match in INLINE_SPAN_RE.finditer(text):
        if match.start() > position:
            parts.append(_plain(text[position:match.start()]))
        if match.group(3) is not None:
            parts.append(TSpan(_plain(match.group(3))).as_role("link"))
        else:
            parts.append(TSpan(_plain(match.group(1) or match.group(2)), font_weight="bold"))
        position = match.end()
    if position < len(text):
        parts.append(_plain(text[position:]))
    return parts or [""]


def read_markdown(data: bytes) -> Document:
    """A Markdown file as themed text: headings, paragraphs, quotes, lists, links and code blocks.

    Each line takes the theme role of what it is (``heading.1`` to ``heading.6``, ``body``,
    ``quote``, ``list``, ``code``; links are ``link`` runs), so the document's theme styles it
    and ``doc.theme = ...`` restyles it. Images and tables are reduced to their text.
    Lines are not re-wrapped.

    Parameters
    ----------
    data : bytes
        UTF-8 Markdown.

    Returns
    -------
    Document
        One ``<text>`` per line or heading, stacked in a group and sized to fit.

    Examples
    --------
    >>> doc = read_markdown(b"# Title\\n\\nSome **bold** text\\n\\n- item")
    >>> [(t.text_content, t.classes) for t in doc[0]]
    [('Title', ['role-heading-1']), ('Some bold text', ['role-body']), ('• item', ['role-list'])]
    """
    lines: list[Line] = []
    in_code = False
    for line in data.decode("utf-8-sig").splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            lines.append(Line((line,), style={"xml_space": "preserve"}, role="code"))
        elif heading := HEADING_RE.match(line):
            level = len(heading.group(1))
            lines.append(Line(tuple(_runs(heading.group(2))), HEADING_SIZES[level], role=f"heading.{level}"))
        elif quote := QUOTE_RE.match(line):
            lines.append(Line(tuple(_runs(quote.group(1).strip())), indent=INDENT_PER_LEVEL, role="quote"))
        elif bullet := BULLET_RE.match(line):
            indent = len(bullet.group(1)) // SPACES_PER_LEVEL * INDENT_PER_LEVEL
            lines.append(Line((BULLET, *_runs(bullet.group(2))), indent=indent, role="list"))
        elif numbered := NUMBERED_RE.match(line):
            indent = len(numbered.group(1)) // SPACES_PER_LEVEL * INDENT_PER_LEVEL
            lines.append(Line((f"{numbered.group(2)}. ", *_runs(numbered.group(3))), indent=indent, role="list"))
        else:
            content = line.strip()
            lines.append(Line(tuple(_runs(content)), role="body") if content else Line(()))
    return _document(stack(lines))


class TextFormat(Format, name="text", extensions=(".txt", ".text")):
    def read(self, data: bytes, **options: Any) -> Document:
        """A plain-text file as one ``<text>`` per line (spaces kept), stacked in a group."""
        return read_text(data, **options)


class MarkdownFormat(Format, name="markdown", extensions=(".md", ".markdown"), priority=PRIORITY_FALLBACK):
    def read(self, data: bytes, **options: Any) -> Document:
        """A Markdown file as themed text: headings, paragraphs, quotes, lists, links and code blocks."""
        return read_markdown(data, **options)

    def recognizes(self, data: bytes) -> bool:
        """A ``#`` heading as the first line; asked last, after every other format."""
        text = text_head(data)
        lines = code_lines(text) if text is not None else []
        return bool(lines) and MARKDOWN_RE.match(lines[0]) is not None
