"""
The interface icons for files and code: a page, a folder, a branch, a terminal, code brackets, blocks and the
window buttons' square.
"""

from __future__ import annotations

from ...model.elements import Element, Rect
from ._constants import INK
from ._draw import group, outline, shape
from ._geometry import circle
from ._registry import ICONS

__all__: list[str] = []


@ICONS.register(name="ui.file")
def file(*, filled: bool = False) -> dict[str, Element]:
    """A page with its top right corner folded."""
    page = "M6.5 3H14L19 8V19.5a1.5 1.5 0 0 1-1.5 1.5H6.5A1.5 1.5 0 0 1 5 19.5V4.5A1.5 1.5 0 0 1 6.5 3Z"
    return {"page": shape(page, filled), "fold": outline("M14 3V8H19")}


@ICONS.register(name="ui.folder")
def folder(*, filled: bool = False) -> dict[str, Element]:
    """A folder with a tab."""
    return {"folder": shape("M4.5 5H9.5L11.5 7.5H19.5a1.5 1.5 0 0 1 1.5 1.5V17.5a1.5 1.5 0 0 1-1.5 1.5H4.5"
                            "A1.5 1.5 0 0 1 3 17.5V6.5A1.5 1.5 0 0 1 4.5 5Z", filled)}


@ICONS.register(name="ui.branch")
def branch() -> dict[str, Element]:
    """A line splitting in two, the ends as rings: a branch of a history."""
    return {"lines": outline("M7 8.5V15.5M17 8.5C17 12.5 7 11.5 7 15.5"),
            "ends": group(*(outline(circle(x, y, 2.5)) for x, y in ((7, 6), (17, 6), (7, 18))))}


@ICONS.register(name="ui.terminal")
def terminal() -> dict[str, Element]:
    """A prompt in a window: a chevron and a cursor line."""
    return {"window": outline("M5 4H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z"),
            "prompt": outline("M7 9L10 12L7 15M12 15H17")}


@ICONS.register(name="ui.code")
def code() -> dict[str, Element]:
    """Angle brackets around a slash."""
    return {"brackets": outline("M8 7L3 12L8 17M16 7L21 12L16 17"), "slash": outline("M13.5 5L10.5 19")}


@ICONS.register(name="ui.blocks")
def blocks(*, filled: bool = False) -> dict[str, Element]:
    """Four squares, one of them lifted off the others: add-ons."""
    squares = [Rect(3.5, 3.5, 7, 7, rx=1.5), Rect(3.5, 13.5, 7, 7, rx=1.5), Rect(13.5, 13.5, 7, 7, rx=1.5),
               Rect(13.5, 3.5, 7, 7, rx=1.5).rotate(15)]
    if filled:
        for square in squares:
            square.fill = INK
    return {f"block_{index}": square for index, square in enumerate(squares, 1)}


@ICONS.register(name="ui.maximize")
def maximize() -> dict[str, Element]:
    """A square outline, the button that makes a window fill the screen."""
    return {"square": Rect(5, 5, 14, 14, rx=1.5)}
