"""
Read the HTML, CSS and JavaScript files the tools ship next to their code, once each, minified.

The files are written to be edited by hand: indented, commented, one rule or statement per line. They are
shrunk when loaded (comments and layout removed), so the page that is served stays small.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import cache
from importlib import resources
from typing import Any

from ._constants import ASSET_FOLDER

__all__ = ["asset", "fill"]

_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_CSS_STRING = re.compile(r"""('[^']*'|"[^"]*")""")
_CSS_PUNCTUATION = re.compile(r"\s*([{};,:])\s*")
_PLACEHOLDER = re.compile(r"\{\{\s*(\w+)\s*\}\}")


def _minify_css(text: str) -> str:
    """The style sheet *text* without comments and layout; quoted strings are left alone."""
    parts = _CSS_STRING.split(_BLOCK_COMMENT.sub("", text))
    for i in range(0, len(parts), 2):
        parts[i] = _CSS_PUNCTUATION.sub(r"\1", re.sub(r"\s+", " ", parts[i]))
    return "".join(parts).strip().replace(";}", "}")


def _minify_js(text: str) -> str:
    """The script *text* without comment lines, blank lines and indentation; line breaks stay."""
    text = _BLOCK_COMMENT.sub("", text)
    lines = (line.strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line and not line.startswith("//"))


def _minify_html(text: str) -> str:
    """The page *text* without comments, with runs of white space as one space and none between tags."""
    text = re.sub(r"\s+", " ", _HTML_COMMENT.sub("", text))
    return re.sub(r">\s+<", "><", text).strip()


_MINIFIERS: dict[str, Callable[[str], str]] = {".css": _minify_css, ".js": _minify_js, ".html": _minify_html}


@cache
def asset(package: str, name: str) -> str:
    """Text of the file *name* in the ``assets`` folder of *package*, minified by its extension.

    Parameters
    ----------
    package : str
        Dotted name of the package holding the folder, as in ``"vecscript.tools._live"``.
    name : str
        File name inside the folder, such as ``"page.css"``.

    Returns
    -------
    str
        The file's text with comments and layout removed (``.css``, ``.js`` and ``.html`` files), read once.

    Examples
    --------
    >>> asset("vecscript.tools._live", "page.css").startswith(":root")
    True
    """
    text = (resources.files(package) / ASSET_FOLDER / name).read_text(encoding="utf-8")
    suffix = name[name.rfind("."):]
    return _MINIFIERS.get(suffix, str.strip)(text)


def fill(template: str, **fields: Any) -> str:
    """*template* with each ``{{ name }}`` replaced by the value of the field *name*.

    Parameters
    ----------
    template : str
        Text with ``{{ name }}`` places.
    **fields
        Values, turned into text with ``str``; a place with no field raises ``KeyError``.

    Returns
    -------
    str
        The filled text. Values are inserted as they are and never searched for places again.

    Examples
    --------
    >>> fill("<b>{{ word }}</b>", word="hi")
    '<b>hi</b>'
    """
    return _PLACEHOLDER.sub(lambda m: str(fields[m.group(1)]), template)
