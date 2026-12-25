"""
The equation group: a typeset formula that keeps its source and converts it to LaTeX, MathML and Office Math.
"""

from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from typing import Literal

from ..._internal._constants import ASCIIMATH_SOURCE, LATEX_SOURCE, MATHML_SOURCE
from ...model.elements import BaselinePoints
from ...model.elements.structure import Group
from ...model.transform.matrix import Point

__all__ = ["Equation"]

Notation = Literal["latex", "mathml", "asciimath"]

_KEYS: dict[str, Notation] = {LATEX_SOURCE: "latex", MATHML_SOURCE: "mathml", ASCIIMATH_SOURCE: "asciimath"}


class Equation(BaselinePoints, Group):
    r"""A typeset formula: a group of glyphs (or math-font text) that keeps its source.

    Made by :func:`svgwriter.math.latex`, :func:`~svgwriter.math.mathml` and
    :func:`~svgwriter.math.asciimath`, and opened again from SVG files as
    itself. Everything a :class:`~svgwriter.Group` does works on it, and like text it has a baseline:
    ``baseline_left``, ``baseline_center`` and ``baseline_right``, the ``"baseline"`` pivot, and
    ``right_of(label, align="baseline")`` to continue a line of text.

    Examples
    --------
    >>> import svgwriter as svg
    >>> formula = svg.math.asciimath("a/b")
    >>> formula.notation, formula.source, formula.to_latex()
    ('asciimath', 'a/b', '\\frac{a}{b}')
    >>> svg.io.parse(formula.to_string()).notation
    'asciimath'
    """

    def _baseline_point(self) -> Point:
        """The start of the baseline: the equation's origin, where the engines set it."""
        return Point(0.0, 0.0)

    @property
    def notation(self) -> Notation:
        """The language of :attr:`source`: ``"latex"``, ``"mathml"`` or ``"asciimath"``.

        Raises
        ------
        ValueError
            If the group keeps no source.

        Examples
        --------
        >>> import svgwriter as svg
        >>> mathml = svg.math.mathml("<math><mi>x</mi></math>")
        >>> mathml.notation
        'mathml'
        """
        for key, name in _KEYS.items():
            if self.get(key) is not None:
                return name
        raise ValueError("this equation keeps no source (data-latex, data-mathml or data-asciimath)")

    @property
    def source(self) -> str:
        """The formula as written, in :attr:`notation`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> asciimath = svg.math.asciimath("x^2")
        >>> asciimath.source
        'x^2'
        """
        key = next(key for key, name in _KEYS.items() if name == self.notation)
        return str(self.get(key))

    def to_mathml(self) -> str:
        """The formula as a MathML ``<math>`` element.

        LaTeX converts through ``latex2mathml`` (the ``office`` extra; Ziamath
        installs it too), AsciiMath through svgwriter's own reader.

        Returns
        -------
        str
            The ``<math>`` element as XML text.

        Raises
        ------
        OfficeExtraError
            If the source is LaTeX and ``latex2mathml`` is missing.

        Examples
        --------
        >>> import svgwriter as svg
        >>> asciimath = svg.math.asciimath("x^2")
        >>> asciimath.to_mathml()
        '<math xmlns="http://www.w3.org/1998/Math/MathML"><msup><mi>x</mi><mn>2</mn></msup></math>'
        """
        notation = self.notation
        if notation == "mathml":
            return self.source
        if notation == "asciimath":
            from ..._internal._math._asciimath import asciimath_to_mathml

            return asciimath_to_mathml(self.source)
        from ..._internal._math._omml import latex_to_mathml

        return latex_to_mathml(self.source)

    def to_omml(self) -> str:
        """The formula as Office Math, the editable equations of Word and PowerPoint.

        Returns
        -------
        str
            An ``<m:oMathPara>`` element as XML text, with the ``m`` namespace declared.

        Raises
        ------
        ValueError
            If the formula uses structure Office Math has no equivalent for here.

        Examples
        --------
        >>> import svgwriter as svg
        >>> asciimath = svg.math.asciimath("a/b")
        >>> "<m:f>" in asciimath.to_omml()
        True
        """
        from ..._internal._math._omml import latex_to_omml, mathml_to_omml

        if self.notation == "latex":
            return latex_to_omml(self.source)
        return mathml_to_omml(self.to_mathml())

    def to_latex(self) -> str:
        r"""The formula as LaTeX math (no delimiters).

        MathML and AsciiMath sources go through Office Math, so structure it
        has no equivalent for raises.

        Returns
        -------
        str
            The LaTeX.

        Raises
        ------
        ValueError
            If the formula cannot be written as LaTeX here.

        Examples
        --------
        >>> import svgwriter as svg
        >>> mathml = svg.math.mathml("<math><msqrt><mi>x</mi></msqrt></math>")
        >>> mathml.to_latex()
        '\\sqrt{x}'
        """
        if self.notation == "latex":
            return self.source
        from ..._internal._math._omml_read import omml_to_latex

        return omml_to_latex(ElementTree.fromstring(self.to_omml()))
