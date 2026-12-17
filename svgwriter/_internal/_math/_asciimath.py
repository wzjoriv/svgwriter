"""
AsciiMath to MathML: a recursive-descent reader of the AsciiMath grammar.

The grammar (asciimath.org)::

    S ::= v | l E r | u S | b S S      simple expression
    I ::= S_S | S^S | S_S^S | S        intermediate expression
    E ::= I E | I/I E                  expression
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass

from ._constants import (
    ASCII_ACCENTS,
    ASCII_BINARY,
    ASCII_FONTS,
    ASCII_FUNCTIONS,
    ASCII_LEFT,
    ASCII_RIGHT,
    ASCII_SYMBOLS,
    ASCII_UNDEROVER,
    MATHML_NS,
)

__all__ = ["asciimath_to_mathml"]

_NUMBER = re.compile(r"\d+(?:\.\d+)?|\.\d+")
_TOKENS = sorted({*ASCII_SYMBOLS, *ASCII_LEFT, *ASCII_RIGHT, *ASCII_ACCENTS, *ASCII_BINARY, *ASCII_FONTS,
                  *ASCII_FUNCTIONS, "sqrt", "abs", "floor", "ceil", "norm", "/", "_", "^", ","},
                 key=len, reverse=True)
_BRACKETS = {"abs": ("|", "|"), "floor": ("⌊", "⌋"), "ceil": ("⌈", "⌉"),
             "norm": ("∥", "∥")}


@dataclass(frozen=True)
class _Token:
    kind: str
    """``"number"``, ``"text"``, ``"letter"`` or ``"symbol"`` (any table entry or other character)."""
    value: str


def _tokens(source: str) -> list[_Token]:
    """Split *source* into tokens, the longest table entry first."""
    found: list[_Token] = []
    index = 0
    while index < len(source):
        char = source[index]
        if char.isspace():
            index += 1
            continue
        if char == '"':
            end = source.find('"', index + 1)
            end = len(source) if end < 0 else end
            found.append(_Token("text", source[index + 1:end]))
            index = end + 1
            continue
        if source.startswith("text(", index):
            end = source.find(")", index + 5)
            end = len(source) if end < 0 else end
            found.append(_Token("text", source[index + 5:end]))
            index = end + 1
            continue
        number = _NUMBER.match(source, index)
        if number:
            found.append(_Token("number", number.group()))
            index = number.end()
            continue
        match = next((token for token in _TOKENS if source.startswith(token, index)), None)
        if match is not None:
            found.append(_Token("symbol", match))
            index += len(match)
            continue
        found.append(_Token("letter" if char.isalpha() else "symbol", char))
        index += 1
    return found


def _element(tag: str, *children: ElementTree.Element, text: str | None = None,
             **attributes: str) -> ElementTree.Element:
    node = ElementTree.Element(tag, attributes)
    node.text = text
    node.extend(children)
    return node


def _row(children: list[ElementTree.Element]) -> ElementTree.Element:
    return children[0] if len(children) == 1 else _element("mrow", *children)


def _unbracketed(node: ElementTree.Element) -> ElementTree.Element:
    """*node* without its outer brackets, as AsciiMath drops them around fractions, scripts and arguments."""
    if node.get("data-bracketed") == "true":
        inner = list(node)
        first, last = inner[0], inner[-1]
        start = 1 if first.tag == "mo" and first.text in {*ASCII_LEFT.values()} else 0
        stop = len(inner) - 1 if last.tag == "mo" and last.text in {*ASCII_RIGHT.values()} else len(inner)
        return _row(inner[start:stop]) if stop > start else _element("mrow")
    return node


class _Reader:
    """The recursive-descent reader over the token list."""

    def __init__(self, tokens: list[_Token]) -> None:
        self.tokens = tokens
        self.index = 0

    def peek(self) -> _Token | None:
        return self.tokens[self.index] if self.index < len(self.tokens) else None

    def take(self) -> _Token:
        token = self.tokens[self.index]
        self.index += 1
        return token

    def expression(self, closing: bool = False) -> list[ElementTree.Element]:
        """E: intermediate expressions, with ``/`` fractions, up to a right bracket (when *closing*) or the end."""
        nodes: list[ElementTree.Element] = []
        while (token := self.peek()) is not None:
            if token.kind == "symbol" and token.value in ASCII_RIGHT:
                if closing:
                    break
                self.take()
                nodes.append(_element("mo", text=ASCII_RIGHT[token.value]))
                continue
            if closing and token.kind == "symbol" and token.value == ",":
                self.take()
                nodes.append(_element("mo", text=","))
                continue
            node = self.intermediate()
            if (after := self.peek()) is not None and after.kind == "symbol" and after.value == "/":
                self.take()
                below = self.intermediate()
                node = _element("mfrac", _unbracketed(node), _unbracketed(below))
            nodes.append(node)
        return nodes

    def intermediate(self) -> ElementTree.Element:
        """I: a simple expression with optional subscript and superscript."""
        base_token = self.peek()
        base = self.simple()
        underover = base_token is not None and base_token.kind == "symbol" and base_token.value in ASCII_UNDEROVER
        lower = upper = None
        if (token := self.peek()) is not None and token.kind == "symbol" and token.value == "_":
            self.take()
            lower = _unbracketed(self.simple())
        if (token := self.peek()) is not None and token.kind == "symbol" and token.value == "^":
            self.take()
            upper = _unbracketed(self.simple())
        if lower is not None and upper is not None:
            return _element("munderover" if underover else "msubsup", base, lower, upper)
        if lower is not None:
            return _element("munder" if underover else "msub", base, lower)
        if upper is not None:
            return _element("mover" if underover else "msup", base, upper)
        return base

    def simple(self) -> ElementTree.Element:  # noqa: PLR0911 - one return per grammar alternative
        """S: a symbol, a bracketed expression, a unary or a binary command."""
        if self.peek() is None:
            return _element("mrow")
        token = self.take()
        if token.kind == "number":
            return _element("mn", text=token.value)
        if token.kind == "text":
            return _element("mtext", text=token.value)
        if token.kind == "letter":
            return _element("mi", text=token.value)
        value = token.value
        if value in ASCII_LEFT:
            return self.bracketed(value)
        if value == "sqrt":
            return _element("msqrt", _unbracketed(self.simple()))
        if value in _BRACKETS:
            left, right = _BRACKETS[value]
            return _element("mrow", _element("mo", text=left), _unbracketed(self.simple()), _element("mo", text=right))
        if value in ASCII_ACCENTS:
            mark, under = ASCII_ACCENTS[value]
            argument = _unbracketed(self.simple())
            return _element("munder" if under else "mover", argument, _element("mo", text=mark),
                            **({"accentunder": "true"} if under else {"accent": "true"}))
        if value in ASCII_FONTS:
            return _element("mstyle", _unbracketed(self.simple()), mathvariant=ASCII_FONTS[value])
        if value in ASCII_BINARY:
            first, second = _unbracketed(self.simple()), _unbracketed(self.simple())
            if value == "frac":
                return _element("mfrac", first, second)
            if value == "root":
                return _element("mroot", second, first)
            if value == "color":
                return _element("mstyle", second, mathcolor="".join(first.itertext()))
            return _element("munder" if value == "underset" else "mover", second, first)
        if value in ASCII_FUNCTIONS:
            return _element("mi", text=value)
        if value in ASCII_SYMBOLS:
            tag, text = ASCII_SYMBOLS[value]
            return _element(tag, text=text)
        return _element("mo", text=value)

    def bracketed(self, left: str) -> ElementTree.Element:
        """``l E r``, a matrix when it holds bracketed rows of equal length."""
        inner = self.expression(closing=True)
        right = self.take().value if self.peek() is not None else ""
        matrix = _matrix(inner)
        children = [matrix] if matrix is not None else inner
        opening, closing = ASCII_LEFT[left], ASCII_RIGHT.get(right, "")
        fence = ([_element("mo", text=opening)] if opening else []) + children + (
            [_element("mo", text=closing)] if closing else [])
        node = _element("mrow", *fence)
        node.set("data-bracketed", "true")
        return node


def _matrix(inner: list[ElementTree.Element]) -> ElementTree.Element | None:
    """An ``mtable`` when *inner* is bracketed rows separated by commas, each with the same number of cells."""
    rows = [node for node in inner if not (node.tag == "mo" and node.text == ",")]
    if len(rows) < 2 or len(inner) != 2 * len(rows) - 1 or any(node.get("data-bracketed") != "true" for node in rows):
        return None
    table = []
    for row in rows:
        content = list(row)[1:-1]
        cells: list[list[ElementTree.Element]] = [[]]
        for node in content:
            if node.tag == "mo" and node.text == ",":
                cells.append([])
            else:
                cells[-1].append(node)
        table.append(cells)
    if len({len(cells) for cells in table}) != 1:
        return None
    return _element("mtable", *(_element("mtr", *(_element("mtd", *cells) for cells in row)) for row in table))


def asciimath_to_mathml(source: str, *, display: bool = False) -> str:
    """The MathML ``<math>`` element (as XML text) for the AsciiMath *source*.

    Parameters
    ----------
    source : str
        AsciiMath, such as ``"sum_(i=1)^n i^3=((n(n+1))/2)^2"``.
    display : bool, optional
        Mark the formula ``display="block"``. Defaults to False.

    Returns
    -------
    str
        A ``<math>`` element in the MathML namespace.

    Notes
    -----
    Reads the grammar of asciimath.org: symbols, sub- and superscripts (as
    limits under and over big operators), ``a/b`` fractions, brackets
    (invisible ``(:`` ``:)`` and ``{:`` ``:}`` too), matrices ``[[a,b],[c,d]]``,
    ``sqrt``, ``root``, ``frac``, ``stackrel``, ``overset``, ``underset``,
    ``color``, accents, font commands, ``abs`` and the like, functions and
    quoted or ``text(...)`` text.

    Examples
    --------
    >>> asciimath_to_mathml("x^2")
    '<math xmlns="http://www.w3.org/1998/Math/MathML"><msup><mi>x</mi><mn>2</mn></msup></math>'
    >>> "<mfrac>" in asciimath_to_mathml("a/b")
    True
    """
    root = _element("math", *_Reader(_tokens(source)).expression(), xmlns=MATHML_NS)
    if display:
        root.set("display", "block")
    for node in root.iter():
        node.attrib.pop("data-bracketed", None)
    return ElementTree.tostring(root, encoding="unicode")
