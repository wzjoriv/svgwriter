"""
``Keyword``, the base of svgwriter's enums of SVG keywords, and ``Strictness``, the parser levels.
"""

from __future__ import annotations

import enum

__all__ = ["Keyword", "Strictness"]


class Keyword(str, enum.Enum):
    """A string enum whose ``str`` and ``format`` give the SVG keyword itself.

    Examples
    --------
    >>> from svgwriter._internal._enums import Keyword
    >>> class Side(Keyword):
    ...     LEFT = "left"
    >>> str(Side.LEFT), f"{Side.LEFT}", Side.LEFT == "left"
    ('left', 'left', True)
    """

    def __str__(self) -> str:
        return str(self.value)

    def __format__(self, spec: str) -> str:
        return format(str(self.value), spec)


class Strictness(enum.IntEnum):
    """How to treat unknown elements and unsupported attributes while parsing.

    Members are ordered by severity, so they compare as integers.

    Attributes
    ----------
    LENIENT : int
        Accept everything silently; unknown elements become generic elements.
    WARN : int
        Accept everything but emit a warning for each problem.
    STRICT : int
        Raise :class:`~svgwriter.errors.SvgParseError` on the first problem.

    See Also
    --------
    svgwriter.formats.io.parse : Parse SVG text using one of these levels.

    Examples
    --------
    >>> import svgwriter as svg
    >>> Strictness = svg.types.Strictness
    >>> Strictness.STRICT > Strictness.LENIENT
    True
    """

    LENIENT = 0
    WARN = 1
    STRICT = 2
