"""
``CodeBlock``: source code as real, highlighted SVG text in the theme's monospace font and code roles.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from ..._internal._component import component
from ..._internal._roles import role_name
from ..._internal._typography._fonts import font_size
from ...model.elements import Element, Group
from ...model.theme.theme import Theme
from ._constants import TAB_SIZE
from ._highlight import Token, split
from ._lines import CodeLook, draw_lines

__all__ = ["CodeBlock", "highlighted_lines"]


def _given(value: float | None, theme_value: float) -> float:
    return float(theme_value if value is None else value)


def highlighted_lines(highlight: int | Collection[int] | None) -> frozenset[int]:
    """The line numbers *highlight* names: one number, several, or None for none."""
    if highlight is None:
        return frozenset()
    if isinstance(highlight, bool):
        raise TypeError(f"highlight takes a line number or several, got {highlight!r}")
    if isinstance(highlight, int):
        return frozenset({highlight})
    return frozenset(int(number) for number in highlight)


@component("code_block")
class CodeBlock(Group):
    """Source code as real text: highlighted, with optional line numbers and highlighted lines.

    Each line is a ``<text>`` with its spaces kept and a ``<tspan>`` per highlighted run, so the code stays
    selectable and searchable. The font is the theme's monospace at its text size, and every color is a
    theme role (``code`` for the text, ``code.keyword``, ``code.string``, ... for the tokens), so a dark
    theme restyles the block. ``font_size=`` and ``font_family=`` set the font instead. The block's top left
    corner is at the origin.

    Parameters
    ----------
    code : str
        The source; ``"\\n"`` starts a line and tabs advance to the next multiple of `tab_size` columns.
    language : str, optional
        The language to highlight, a Pygments name or alias (``"python"``, ``"js"``, ``"rust"``,
        ``"bash"``, ``"diff"``, ...); None or ``"text"`` draws plain code. Defaults to ``"python"``.
    line_numbers : bool, optional
        Number the lines in a gutter at the left. Defaults to False.
    start : int, optional
        The number of the first line. Defaults to 1.
    prompt : str, optional
        Makes the code a terminal session: lines starting with it are commands, the prompt in the
        ``code.prompt`` role and the command highlighted in `language`, and the other lines are output
        (``code.output``); ``""`` makes every line output. Defaults to None, all code.
    highlight : int or collection of int, optional
        Numbers of lines to mark with a band across the block (counted from `start`). Defaults to ().
    padding : float, optional
        Space around the code, in user units. Defaults to None, the theme's ``code.padding`` dimension (12 in
        ``default``).
    line_height : float, optional
        Distance between baselines as a multiple of the font size. Defaults to None, the theme's
        ``code.line_height`` (1.5 in ``default``).
    tab_size : int, optional
        Columns between tab stops. Defaults to 4.
    background : bool, optional
        Draw the rounded background (the ``code.background`` role). Defaults to True.
    corner_radius : float, optional
        Corner radius of the background. Defaults to None, the theme's ``code.radius`` (6 in ``default``).
    min_width : float, optional
        Least width of the block, so a band or background can span a wider box. Defaults to 0.
    **attributes
        Attributes of the block's group (``font_size=``, ``font_family=``, ``id=``, ...); ``color_scheme="dark"``
        draws the block in the dark side of the theme whatever is around it (see
        :attr:`svgwriter.Element.color_scheme`).

    Raises
    ------
    svgwriter.errors.UnknownNameError
        If Pygments is installed and has no highlighter for `language`.

    See Also
    --------
    svgwriter.mockups.Editor : A code editor window around a block.
    svgwriter.TextBlock : Wrapped prose.

    Notes
    -----
    Highlighting uses Pygments, the optional ``code`` extra (``pip install 'pysvgwriter[code]'``). Without it
    the code is drawn plain in the text color, and naming a language warns once. The token roles are
    ``code.keyword``, ``code.string``, ``code.comment``, ``code.number``, ``code.constant``,
    ``code.function``, ``code.type``, ``code.decorator``, ``code.operator``, ``code.punctuation``,
    ``code.inserted``, ``code.deleted``, ``code.prompt``, ``code.output`` and ``code.error``; the line
    numbers are ``code.gutter``, the bands ``code.highlight``. A theme sets any of them, and its
    ``[dimensions.code]`` table sets the sizes left at None (``padding``, ``radius``, ``line_height``,
    ``gutter_gap``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> block = svg.CodeBlock("def greet(name):\\n    return f'Hi {name}'", line_numbers=True, highlight=2)
    >>> len(block.find_all("text"))
    4
    >>> block.code = "x = 1"
    >>> [line.text_content for line in block.find_all("text")]
    ['1', 'x = 1']
    >>> bare = svg.CodeBlock("plain words", language=None, background=False)
    >>> [rect.classes for rect in bare.find_all("rect")]
    [[]]
    >>> session = svg.CodeBlock("$ echo hi\\nhi", language=None, prompt="$ ")
    >>> [span.text_content for span in session.find_all("tspan")]
    ['$ ', 'hi']
    """

    code: str
    language: str | None = "python"
    line_numbers: bool = False
    start: int = 1
    prompt: str | None = None
    highlight: Any = ()
    padding: float | None = None
    line_height: float | None = None
    tab_size: int = TAB_SIZE
    background: bool = True
    corner_radius: float | None = None
    min_width: float = 0.0

    @property
    def lines(self) -> list[list[Token]]:
        """The code as lines of ``(role, text)`` runs, the role None for the text's own color.

        Examples
        --------
        >>> import svgwriter as svg
        >>> code = svg.CodeBlock("a\\nb", language=None)
        >>> code.lines
        [[(None, 'a')], [(None, 'b')]]
        """
        try:
            return self._tokens()
        except AttributeError as error:  # an unknown language would read as a missing attribute
            raise ValueError(str(error)) from error

    def _tokens(self) -> list[list[Token]]:
        return split(str(self.code), self.language, int(self.tab_size), self.prompt)

    def draw(self) -> list[Element]:
        """The background, the highlighted lines, the line numbers and the code.

        Returns
        -------
        list of Element
            One group of the block's parts, in the ``code`` role.

        Examples
        --------
        >>> import svgwriter as svg
        >>> code_block = svg.CodeBlock("x = 1")
        >>> [part.tag for part in code_block.draw()[0]]
        ['rect', 'text']
        """
        given_size, given_family = self.get("font-size"), self.get("font-family")
        size, family = CodeLook.font(None if given_size is None else font_size(given_size),
                                     None if given_family is None else str(given_family))
        sizes = Theme.current().dimensions
        look = CodeLook(size, family, _given(self.line_height, sizes["code.line_height"]),
                        _given(self.padding, sizes["code.padding"]), bool(self.line_numbers), int(self.start),
                        highlighted_lines(self.highlight), bool(self.background),
                        _given(self.corner_radius, sizes["code.radius"]), float(self.min_width),
                        float(sizes["code.gutter_gap"]))
        drawn, _, _ = draw_lines(self._tokens(), look)
        body = Group(*drawn).as_role(role_name("code"))
        if given_size is not None:
            body.set("font-size", size)
        if given_family is not None:
            body.set("font-family", family)
        return [body]
