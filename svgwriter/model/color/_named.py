"""
The CSS color keywords: the 147 of SVG 1.1 and ``rebeccapurple``.
"""

from __future__ import annotations

from typing import Final

from ._constants import NAMED_TABLE, PARSE_ONLY_NAMES

__all__ = [
    "NAMED_COLORS",
    "standard_name",
]


def _build() -> dict[str, tuple[int, int, int]]:
    table = {}
    for line in NAMED_TABLE.strip().splitlines():
        hexcode, *names = line.split()
        rgb = (int(hexcode[0:2], 16), int(hexcode[2:4], 16), int(hexcode[4:6], 16))
        table.update(dict.fromkeys(names, rgb))
    return dict(sorted(table.items()))


NAMED_COLORS: Final[dict[str, tuple[int, int, int]]] = _build()


def standard_name(text: str) -> str:
    """The SVG keyword *text* reads as when it is a color name only svgwriter parses; other text unchanged.

    Examples
    --------
    >>> from svgwriter.model.color._named import standard_name
    >>> standard_name("tomato")
    'tomato'
    """
    return PARSE_ONLY_NAMES.get(text.strip().lower(), text)
