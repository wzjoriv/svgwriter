"""
Lines of tokens drawn as real text: one ``<text>`` per line with a ``<tspan>`` per highlighted run, the
line numbers, the highlighted lines and the background.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass

from ...model.elements import Element, Rect, Text, TSpan
from ...model.theme.theme import Theme
from ._constants import BASELINE, GUTTER_GAP
from ._highlight import Token

__all__ = ["CodeLook", "draw_lines", "role", "text_width"]


def role(name: str, dark: bool) -> str:
    """The theme role ``code.<name>`` (``code`` for the text itself), or its dark twin."""
    base = "code" if name == "text" else f"code.{name}"
    return f"{base}.dark" if dark else base


def text_width(text: str, family: str, size: float) -> float:
    """Advance width of *text* in *family* at *size*."""
    from ...ops._text_ops import text_width as measure

    return measure(text, font_family=family, font_size=size) if text else 0.0


@dataclass(frozen=True)
class CodeLook:
    """How lines of code are set: the font, the spacing, the gutter, the highlighted lines and the background."""

    size: float
    family: str
    line_height: float
    padding: float
    numbers: bool = False
    start: int = 1
    highlight: Collection[int] = ()
    background: bool = True
    radius: float = 0.0
    min_width: float = 0.0
    dark: bool = False

    @staticmethod
    def font(size: float | None, family: str | None) -> tuple[float, str]:
        """The font size and family, the theme's text size and monospace family where None."""
        fonts = Theme.current().fonts
        return (float(fonts.sizes["text"]) if size is None else float(size),
                str(fonts.monospace) if family is None else str(family))


def _line(tokens: Sequence[Token], x: float, y: float, dark: bool) -> Text:
    """One line as text with its spaces kept, each highlighted run a tspan in its role."""
    line = Text(x=x, y=y, xml_space="preserve")
    for name, words in tokens:
        line.add(words if name is None else TSpan(words).as_role(role(name, dark)))
    return line


def draw_lines(lines: Sequence[Sequence[Token]], look: CodeLook) -> tuple[list[Element], float, float]:
    """The elements drawing *lines* from the origin, with the width and height they take.

    The gutter holds the line numbers counted from ``look.start``; the highlighted lines (by number) get a
    band across the whole width. Without a background an unpainted box keeps the padding in the bounds.
    """
    size, step, pad = look.size, look.size * look.line_height, look.padding
    advance = text_width("0" * 10, look.family, size) / 10
    last = look.start + max(len(lines), 1) - 1
    gutter = (len(str(last)) + GUTTER_GAP) * advance if look.numbers else 0.0
    widest = max((text_width("".join(words for _, words in tokens), look.family, size) for tokens in lines),
                 default=0.0)
    width = max(look.min_width, pad + gutter + widest + pad)
    height = pad + step * len(lines) + pad
    drawn: list[Element] = []
    if look.background:
        drawn.append(Rect(0, 0, width, height, rx=look.radius or None).as_role(role("background", look.dark)))
    else:
        drawn.append(Rect(0, 0, width, height, fill="none", stroke="none"))
    for index in range(len(lines)):
        if look.start + index in look.highlight:
            drawn.append(Rect(0, pad + index * step, width, step).as_role(role("highlight", look.dark)))
    for index, tokens in enumerate(lines):
        baseline = pad + (index + 0.5) * step + BASELINE * size
        if look.numbers:
            drawn.append(Text(str(look.start + index), x=pad + gutter - GUTTER_GAP * advance, y=baseline,
                              text_anchor="end").as_role(role("gutter", look.dark)))
        if tokens:
            drawn.append(_line(tokens, pad + gutter, baseline, look.dark))
    return drawn, width, height
