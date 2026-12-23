"""
Shared pieces of the interface components: tone roles, the font size a component draws at, measured text and checks.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Literal

from ..._internal._roles import role_name
from ..._internal._typography._fonts import font_size as font_size_value
from ...model.elements import Element, Group, Line, Path, Text
from ...model.theme.theme import Theme
from ._constants import CHECK_MARK, SIZES, TEXT_MIDDLE, TONES

if TYPE_CHECKING:
    from ...types import TextAnchor

Tone = Literal["neutral", "primary", "info", "success", "warning", "error"]
"""The tones of the interface components."""
Variant = Literal["soft", "solid", "outline"]
"""How a badge is painted."""
ButtonVariant = Literal["solid", "soft", "outline", "ghost"]
"""How a button is painted."""
Status = Literal["online", "away", "busy", "offline"]
"""The status dot of an avatar."""

__all__ = ["ButtonVariant", "Status", "Tone", "Variant", "check", "check_mark", "check_tone", "chevron", "colored_line",
           "font_of", "label", "measure", "tinted", "tone_role", "ui_role", "wrap"]


def ui_role(part: str) -> str:
    """The theme role of an interface part (``ui.track``, ``ui.text``)."""
    return role_name("ui", part)


def tone_role(tone: str, part: str | None = None) -> str:
    """The role of *tone*'s *part* (``ui.success.soft``), or of its full fill without a part."""
    return role_name(f"ui.{tone}", part)


def check(owner: str, name: str, value: Any, choices: Sequence[str]) -> str:
    """*value* when it is one of *choices* (``-`` read as ``_``), else a ValueError naming them."""
    text = str(value).replace("-", "_")
    if text not in choices:
        raise ValueError(f"unknown {owner} {name} {value!r}: use {', '.join(map(repr, choices))}")
    return text


def check_tone(owner: str, tone: Any) -> str:
    """*tone* when it is a tone (``"success"``), else a ValueError naming the tones."""
    return check(owner, "tone", tone, TONES)


def font_of(element: Element, kind: str) -> float:
    """The font size *element* draws at: its own ``font_size=``, or the theme's size for *kind* of text."""
    given = element.get("font-size")
    if given is not None:
        return font_size_value(given)
    return float(Theme.current().fonts.sizes[SIZES[kind]])


def measure(content: str, size: float, *, bold: bool = False, monospace: bool = False) -> float:
    """Advance width of *content* in the current theme's font at *size*."""
    from ...ops._text_ops import text_width

    fonts = Theme.current().fonts
    family = str(fonts.monospace if monospace else fonts.family)
    return text_width(content, font_family=family, font_size=size, font_weight="bold" if bold else "normal")


def wrap(content: str, size: float, width: float, *, bold: bool = False) -> list[str]:
    """*content* broken into lines at most *width* wide at *size*, at spaces; ``"\\n"`` always breaks."""
    lines: list[str] = []
    for paragraph in content.split("\n"):
        line = ""
        for word in paragraph.split():
            trial = f"{line} {word}" if line else word
            if line and measure(trial, size, bold=bold) > width:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    return lines


def label(content: str, x: float, middle: float, size: float, role: str | None, *, anchor: TextAnchor = "start",
          bold: bool = False) -> Text:
    """One line of text in *role* (None for the color around it), its line centered on *middle*."""
    words = Text(content, x=x, y=middle + size * TEXT_MIDDLE, font_size=size,
                 text_anchor=None if anchor == "start" else anchor)
    if bold:
        words.set("font-weight", "bold")
    return words if role is None else words.as_role(role)


def check_mark(x: float, y: float, size: float, width: float, role: str) -> Path:
    """A check mark filling the square *size* wide at *x*, *y*, as a stroke *width* wide in the color of *role*."""
    d = "M" + " L".join(f"{x + size * across:g} {y + size * down:g}" for across, down in CHECK_MARK)
    mark = Path(d, fill="none", stroke="currentColor", stroke_width=width, stroke_linecap="round",
                stroke_linejoin="round")
    return mark.as_role(role)


def chevron(x: float, middle: float, half: float, width: float, role: str) -> Path:
    """A chevron pointing right, *half* tall above and below *middle*, its back at *x*, in the color of *role*."""
    d = f"M{x:g} {middle - half:g} L{x + half:g} {middle:g} L{x:g} {middle + half:g}"
    mark = Path(d, fill="none", stroke="currentColor", stroke_width=width, stroke_linecap="round",
                stroke_linejoin="round")
    return mark.as_role(role)


def tinted(content: Element, role: str) -> Group:
    """*content* (an icon) in a group taking *role*, so the icon draws in the role's color."""
    return Group(content).as_role(role)


def colored_line(x1: float, y1: float, x2: float, y2: float, width: float, role: str) -> Line:
    """A round-capped line *width* wide in the color of *role* (a role that sets ``color``)."""
    line = Line(x1, y1, x2, y2, stroke="currentColor", stroke_width=width, stroke_linecap="round")
    return line.as_role(role)
