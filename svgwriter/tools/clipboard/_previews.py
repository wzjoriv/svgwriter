"""
Pictures of clipboard formats and pasted clips: tables of formats, and a thumbnail of what was pasted.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ..._internal._constants import GHOST, HEADING_SIZE, LABEL_SIZE, OUTLINE
from ..._internal._previews import _group, _label
from ._constants import PLATFORMS, THUMBNAIL

if TYPE_CHECKING:
    from ._clip import Clip, ClipItem
    from ._format import ClipboardFormat

__all__ = ["clip_picture", "format_picture", "formats_picture", "items_picture"]

ROW = LABEL_SIZE * 1.5
CHARACTER = LABEL_SIZE * 0.55
"""Width of a label character, for sizing columns."""


def _table(rows: Sequence[Sequence[str]], headings: Sequence[str], x: float = 0, y: float = 0) -> Any:
    """Rows of text under bold headings, each column as wide as its longest cell; the group's height follows."""
    group = _group()
    widths = [max(len(str(cell)) for cell in column) * CHARACTER + LABEL_SIZE
              for column in zip(headings, *rows, strict=True)]
    left = [x + sum(widths[:index]) for index in range(len(widths))]
    for column, heading in enumerate(headings):
        _label(group, heading, left[column], y + LABEL_SIZE, font_weight="bold")
    group.line(x, y + LABEL_SIZE * 1.4, x + sum(widths), y + LABEL_SIZE * 1.4, stroke=GHOST, stroke_width=0.5)
    for row, cells in enumerate(rows, start=1):
        for column, cell in enumerate(cells):
            _label(group, str(cell), left[column], y + LABEL_SIZE + row * ROW, fill=OUTLINE)
    return group


def _size(size: int | None) -> str:
    if size is None:
        return "handle"
    if size < 1024:
        return f"{size} B"
    return f"{size / 1024:.1f} KB" if size < 1024 * 1024 else f"{size / 1024 / 1024:.1f} MB"


def items_picture(items: Sequence[ClipItem], y: float = 0) -> Any:
    """The format table of a clip: MIME type, the system's name and size."""
    rows = [(item.mime, item.name if item.name != item.mime else "", _size(item.size)) for item in items]
    return _table(rows or [("(empty)", "", "")], ("format", "system name", "size"), y=y)


def format_picture(entry: ClipboardFormat) -> Any:
    """A card for one format: its MIME type, what it becomes, and its name on each system."""
    group = _group()
    _label(group, entry.mime, 0, HEADING_SIZE, size=HEADING_SIZE)
    becomes = ", ".join(entry.becomes()) or "raw bytes only"
    writes = "copy writes it" if any(entry.writable(system) for system in PLATFORMS) else "read only"
    _label(group, f"rank {entry.rank} · becomes {becomes} · {writes}", 0, HEADING_SIZE + ROW, fill=GHOST)
    rows = [(system, ", ".join(entry.names(system)) or "-", "yes" if entry.offered_on(system) else "")
            for system in PLATFORMS]
    group.add(_table(rows, ("system", "names", "copied"), y=HEADING_SIZE + ROW * 1.5))
    return group


def formats_picture(entries: Sequence[ClipboardFormat]) -> Any:
    """The registry as a table: every format by rank with what it becomes and where copy writes it."""
    group = _group()
    _label(group, f"clipboard formats ({len(entries)})", 0, HEADING_SIZE, size=HEADING_SIZE)
    rows = [(entry.mime, str(entry.rank), ", ".join(entry.becomes()) or "-",
             ", ".join(system for system in PLATFORMS if entry.offered_on(system))
             or ("when named" if any(entry.writable(system) for system in PLATFORMS) else "read only"))
            for entry in entries]
    group.add(_table(rows, ("format", "rank", "becomes", "copied on"), y=HEADING_SIZE + LABEL_SIZE * 0.5))
    return group


def clip_picture(clip: Clip) -> Any:
    """The format table beside a thumbnail of the richest format that becomes a drawing."""
    from ...document import Document
    from ...model.elements import Element
    from ...model.elements.structure import Svg

    group = _group()
    _label(group, f"clipboard ({len(clip)} formats)", 0, HEADING_SIZE, size=HEADING_SIZE)
    left = 0.0
    try:
        drawing = clip.to(Document) if clip else None
    except Exception:  # noqa: BLE001 - the table still shows what is there
        drawing = None
    if drawing is not None:
        root = drawing.root
        width, height = float(root.width or THUMBNAIL), float(root.height or THUMBNAIL)
        scale = min(THUMBNAIL / width, THUMBNAIL / height) if width > 0 and height > 0 else 1.0
        frame = Svg(x=0, y=HEADING_SIZE + LABEL_SIZE, width=width * scale, height=height * scale,
                    view_box=root.view_box or (0, 0, width, height))
        for child in root.children:
            if isinstance(child, Element):
                frame.add(child.copy())
        group.rect(0, HEADING_SIZE + LABEL_SIZE, width * scale, height * scale, fill="none", stroke=GHOST,
                   stroke_width=0.5)
        group.add(frame)
        left = width * scale + LABEL_SIZE * 2
    table = items_picture(clip.formats, y=HEADING_SIZE + LABEL_SIZE * 0.5)
    if left:
        table.set("transform", f"translate({left:g} 0)")
    group.add(table)
    return group
