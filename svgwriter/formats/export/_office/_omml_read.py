"""
Office Math (OMML) to LaTeX, so equations read from PowerPoint and Word typeset again as math.
"""

from __future__ import annotations

import functools
from typing import Any

from ._constants import ACCENT_COMMANDS, FUNCTION_NAMES, LATEX_ESCAPES, M_NS

__all__ = ["omml_to_latex"]


def omml_to_latex(element: Any) -> str:
    r"""The LaTeX math of the Office equations under *element* (an ``<m:oMathPara>``, ``<m:oMath>`` or a parent).

    Parameters
    ----------
    element : lxml element
        An equation, or an element holding equations (a paragraph, a text body).

    Returns
    -------
    str
        The math without delimiters; equations side by side are joined by a space.

    Notes
    -----
    Maps runs, fractions, scripts, radicals, n-ary operators, accents, bars,
    delimiters, functions, limits, group characters and matrices; other
    structures keep their contents. Symbols become their LaTeX commands
    (``σ`` to ``\sigma``) when ``latex2mathml`` is installed.

    Examples
    --------
    >>> from lxml import etree
    >>> from svgwriter.formats.export._office._omml_read import omml_to_latex
    >>> xml = ('<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><m:f><m:num>'
    ...        '<m:r><m:t>a</m:t></m:r></m:num><m:den><m:r><m:t>b</m:t></m:r></m:den></m:f></m:oMath>')
    >>> omml_to_latex(etree.fromstring(xml))
    '\\frac{a}{b}'
    """
    if _name(element) in ("oMath", "oMathPara"):
        roots = [element]
    else:
        roots = [node for node in element.iter(_m("oMathPara"), _m("oMath"))
                 if _name(node) == "oMathPara" or _name(node.getparent()) != "oMathPara"]
    return " ".join(_row(root) for root in roots).strip()


def _m(name: str) -> str:
    return f"{{{M_NS}}}{name}"


def _name(node: Any) -> str:
    tag = node.tag if node is not None and isinstance(node.tag, str) else ""
    return tag.rsplit("}", 1)[-1]


def _value(node: Any, path: str, default: str) -> str:
    found = node.find(path.replace("m:", f"{{{M_NS}}}"))
    if found is None:
        return default
    return str(found.get(_m("val"), default))


def _part(node: Any, name: str) -> str:
    found = node.find(_m(name))
    return _row(found) if found is not None else ""


def _group(text: str) -> str:
    return text if len(text) == 1 else "{" + text + "}"


def _row(node: Any) -> str:
    return "".join(_node(child) for child in node)


def _node(node: Any) -> str:
    name = _name(node)
    if name.endswith("Pr") or name in ("", "rPr"):
        return ""
    handler = _HANDLERS.get(name)
    return handler(node) if handler is not None else _row(node)


def _run(node: Any) -> str:
    text = "".join(t.text or "" for t in node.iter(_m("t")))
    if not text:
        return ""
    if node.find(f"{_m('rPr')}/{_m('nor')}") is not None:
        return r"\text{" + text + "}"
    if text in FUNCTION_NAMES:
        return "\\" + text + " "
    if _value(node, "m:rPr/m:sty", "") == "p" and len(text) > 1 and text.isalpha():
        return r"\mathrm{" + text + "}"
    return "".join(_symbol(character) for character in text)


def _symbol(character: str) -> str:
    if character in LATEX_ESCAPES:
        return LATEX_ESCAPES[character]
    command = _commands().get(character)
    return command + " " if command else character


@functools.cache
def _commands() -> dict[str, str]:
    """LaTeX commands by the character they draw, the shortest spelling of each."""
    try:
        from latex2mathml.symbols_parser import SYMBOLS
    except ImportError:
        return {}
    found: dict[str, str] = {}
    for command, code in SYMBOLS.items():
        if not (isinstance(code, str) and command.startswith("\\") and command[1:].isalpha()):
            continue
        try:
            character = chr(int(code, 16))
        except ValueError:
            continue
        if not character.isascii() and (character not in found or len(command) < len(found[character])):
            found[character] = command
    return found


def _fraction(node: Any) -> str:
    return r"\frac{" + _part(node, "num") + "}{" + _part(node, "den") + "}"


def _scripts(node: Any) -> str:
    base = _group(_part(node, "e"))
    lower = "_{" + _part(node, "sub") + "}" if node.find(_m("sub")) is not None else ""
    upper = "^{" + _part(node, "sup") + "}" if node.find(_m("sup")) is not None else ""
    return "{}" + lower + upper + base if _name(node) == "sPre" else base + lower + upper


def _radical(node: Any) -> str:
    degree = _part(node, "deg")
    hidden = _value(node, "m:radPr/m:degHide", "0") in ("1", "on", "true")
    return r"\sqrt" + ("" if hidden or not degree else "[" + degree + "]") + "{" + _part(node, "e") + "}"


def _nary(node: Any) -> str:
    operator = _symbol(_value(node, "m:naryPr/m:chr", "∫")).strip()
    lower = "" if _value(node, "m:naryPr/m:subHide", "0") in ("1", "on", "true") else _part(node, "sub")
    upper = "" if _value(node, "m:naryPr/m:supHide", "0") in ("1", "on", "true") else _part(node, "sup")
    return (operator + ("_{" + lower + "}" if lower else "") + ("^{" + upper + "}" if upper else "") + " "
            + _part(node, "e"))


def _accent(node: Any) -> str:
    mark = _value(node, "m:accPr/m:chr", "̂")
    return ACCENT_COMMANDS.get(mark, r"\hat") + "{" + _part(node, "e") + "}"


def _bar(node: Any) -> str:
    command = r"\underline" if _value(node, "m:barPr/m:pos", "bot") == "bot" else r"\overline"
    return command + "{" + _part(node, "e") + "}"


def _delimiter(node: Any) -> str:
    begin, end = _value(node, "m:dPr/m:begChr", "("), _value(node, "m:dPr/m:endChr", ")")
    separator = _value(node, "m:dPr/m:sepChr", "|")
    inner = (" " + _symbol(separator) + " ").join(_row(item) for item in node.findall(_m("e")))
    return r"\left" + (_symbol(begin) or ".") + " " + inner + r" \right" + (_symbol(end) or ".")


def _function(node: Any) -> str:
    name = _part(node, "fName").strip()
    if name.startswith(r"\mathrm{"):
        name = r"\operatorname{" + name.removeprefix(r"\mathrm{")
    return name + " " + _part(node, "e")


def _limit(node: Any) -> str:
    script = "_" if _name(node) == "limLow" else "^"
    return _part(node, "e").strip() + script + "{" + _part(node, "lim") + "}"


def _group_character(node: Any) -> str:
    over = _value(node, "m:groupChrPr/m:chr", "⏟") == "⏞"
    return (r"\overbrace{" if over else r"\underbrace{") + _part(node, "e") + "}"


def _matrix(node: Any) -> str:
    rows = [" & ".join(_row(cell) for cell in row.findall(_m("e"))) for row in node.findall(_m("mr"))]
    return r"\begin{matrix}" + r" \\ ".join(rows) + r"\end{matrix}"


def _equation_array(node: Any) -> str:
    return r" \quad ".join(_row(item) for item in node.findall(_m("e")))


_HANDLERS = {
    "r": _run, "f": _fraction, "sSub": _scripts, "sSup": _scripts, "sSubSup": _scripts, "sPre": _scripts,
    "rad": _radical, "nary": _nary, "acc": _accent, "bar": _bar, "d": _delimiter, "func": _function,
    "limLow": _limit, "limUpp": _limit, "groupChr": _group_character, "m": _matrix, "eqArr": _equation_array,
}
"""Converters by OMML element name; others keep their contents."""
