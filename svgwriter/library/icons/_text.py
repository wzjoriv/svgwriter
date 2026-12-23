"""
The text icons: the buttons of a text editor, for type styles, alignment, lists and indents.
"""

from __future__ import annotations

from ...model.elements import Element
from ._draw import dots, group, outline, shape
from ._geometry import circle
from ._registry import ICONS

__all__: list[str] = []


@ICONS.register(name="text.bold")
def bold() -> dict[str, Element]:
    """A heavy letter B."""
    return {"letter": outline("M7 4.5H12.75a3.75 3.75 0 0 1 0 7.5H7ZM7 12H13.75a4 4 0 0 1 0 8H7Z")}


@ICONS.register(name="text.italic")
def italic() -> dict[str, Element]:
    """A slanted letter I."""
    return {"letter": outline("M10 4.5H18M6 19.5H14M14.5 4.5L9.5 19.5")}


@ICONS.register(name="text.underline")
def underline() -> dict[str, Element]:
    """A letter U above a line."""
    return {"letter": outline("M7 4V10.5a5 5 0 0 0 10 0V4"), "line": outline("M5 20.5H19")}


@ICONS.register(name="text.strikethrough")
def strikethrough() -> dict[str, Element]:
    """A letter S struck through by a line."""
    return {"letter": outline("M16.5 6.5C15.75 5 14 4 12 4C9.25 4 7.5 5.5 7.5 7.75c0 1.4.8 2.45 2.25 3.1"
                              "M14.75 13.25c1.3.65 2 1.65 2 3C16.75 18.5 14.75 20 12 20c-2.25 0-4-1-4.75-2.75"),
            "line": outline("M4 12H20")}


@ICONS.register(name="text.heading")
def heading() -> dict[str, Element]:
    """A letter H."""
    return {"letter": outline("M6 4V20M18 4V20M6 12H18")}


@ICONS.register(name="text.font")
def font() -> dict[str, Element]:
    """A letter A: the typeface."""
    return {"letter": outline("M5 20L12 4L19 20M7.75 14H16.25")}


@ICONS.register(name="text.paragraph")
def paragraph() -> dict[str, Element]:
    """The paragraph mark."""
    return {"mark": outline("M17 4V20M13 4V20M18.5 4H10.5a4 4 0 0 0 0 8H13")}


@ICONS.register(name="text.quote")
def quote(*, filled: bool = False) -> dict[str, Element]:
    """Two opening quotation marks."""
    return {"tails": outline("M4.5 14V12.5C4.5 9.25 6.25 7 9 6M13.5 14V12.5C13.5 9.25 15.25 7 18 6"),
            "dots": group(shape(circle(7, 14.5, 2.5), filled), shape(circle(16, 14.5, 2.5), filled))}


def _lines(*spans: tuple[float, float]) -> str:
    """Lines of text at rows 6, 10, 14 and 18, each from the left and right ends given."""
    return "".join(f"M{left:g} {6 + 4 * row}H{right:g}" for row, (left, right) in enumerate(spans))


@ICONS.register(name="text.align_left")
def align_left() -> dict[str, Element]:
    """Lines of text flush with the left edge."""
    return {"lines": outline(_lines((4, 20), (4, 14), (4, 20), (4, 14)))}


@ICONS.register(name="text.align_center")
def align_center() -> dict[str, Element]:
    """Lines of text centered."""
    return {"lines": outline(_lines((4, 20), (7, 17), (4, 20), (7, 17)))}


@ICONS.register(name="text.align_right")
def align_right() -> dict[str, Element]:
    """Lines of text flush with the right edge."""
    return {"lines": outline(_lines((4, 20), (10, 20), (4, 20), (10, 20)))}


@ICONS.register(name="text.justify")
def justify() -> dict[str, Element]:
    """Lines of text flush with both edges."""
    return {"lines": outline(_lines((4, 20), (4, 20), (4, 20), (4, 20)))}


@ICONS.register(name="text.indent")
def indent() -> dict[str, Element]:
    """Lines of text, the middle ones moved right by an arrow."""
    return {"lines": outline("M4 5H20M11 10H20M11 14H20M4 19H20"), "arrow": outline("M4 9L7 12L4 15")}


@ICONS.register(name="text.outdent")
def outdent() -> dict[str, Element]:
    """Lines of text, the middle ones moved back left by an arrow."""
    return {"lines": outline("M4 5H20M11 10H20M11 14H20M4 19H20"), "arrow": outline("M7 9L4 12L7 15")}


@ICONS.register(name="text.bullet_list")
def bullet_list() -> dict[str, Element]:
    """Three lines, each after a dot."""
    return {"bullets": dots([(5, 6), (5, 12), (5, 18)], 1.5), "lines": outline("M9.5 6H20M9.5 12H20M9.5 18H20")}


@ICONS.register(name="text.numbered_list")
def numbered_list() -> dict[str, Element]:
    """Two lines, after the numbers one and two."""
    return {"numbers": outline("M4.5 4.5L6 3.5V9.5M4.5 15.5a1.5 1.5 0 0 1 3 .25c0 1.25-3 2.5-3 4.25H7.75"),
            "lines": outline("M11 6.5H20M11 17.5H20")}
