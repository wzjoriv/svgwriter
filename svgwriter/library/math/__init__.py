r"""
Equations: LaTeX and MathML typeset as glyph outlines or as real text in an embedded math font.

Functions
---------
latex
    A LaTeX formula as an equation group (also ``svg.latex``).
mathml
    A MathML formula as an equation group.
asciimath
    An AsciiMath formula as an equation group.

Classes
-------
Equation
    The group these return: keeps the source, converts it with ``to_latex``,
    ``to_mathml`` and ``to_omml``.

Attributes
----------
engines
    The typesetters usable now, in the order ``engine="auto"`` tries them
    (``"tex"``, ``"ziamath"``, ``"mathtext"``); checked afresh on every read.

Notes
-----
Every equation group keeps its source (``data-latex``, ``data-mathml`` or
``data-asciimath``)
and font size (``data-math-size``), carries a ``<title>`` and an
``aria-label`` with the source for screen readers, and is written as an
editable equation by the PowerPoint and Word exports.

Examples
--------
>>> import svgwriter as svg
>>> svg.math.latex is svg.latex
True
>>> set(svg.math.engines) <= {"tex", "ziamath", "mathtext"}
True
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ._equation import Equation
    from ._typeset import asciimath, latex, mathml

    engines: tuple[str, ...]

__all__ = ["Equation", "asciimath", "engines", "latex", "mathml"]


def __getattr__(name: str) -> Any:
    """Import the typesetters on first use; ``engines`` is computed on every read."""
    if name in ("asciimath", "latex", "mathml"):
        from . import _typeset

        value = getattr(_typeset, name)
        globals()[name] = value
        return value
    if name == "Equation":
        from ._equation import Equation

        globals()[name] = Equation
        return Equation
    if name == "engines":
        from ._typeset import available_engines

        return available_engines()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(__all__)
