"""
XML escaping for text and attribute values.
"""

from __future__ import annotations

from ._constants import ATTRIBUTE_TABLE, TEXT_TABLE

__all__ = ["escape_attribute", "escape_quoted", "escape_text", "quote_attribute"]

_QUOTED_TABLE = {**TEXT_TABLE, ord('"'): "&quot;"}
_LINE_TABLE = {**TEXT_TABLE, ord("\n"): "&#10;", ord("\r"): "&#13;", ord("\t"): "&#9;"}


def escape_text(text: str) -> str:
    """Escape character data."""
    return text.translate(TEXT_TABLE)


def escape_attribute(text: str) -> str:
    """Escape a value for use inside double quotes."""
    return text.translate(ATTRIBUTE_TABLE)


def escape_quoted(text: str) -> str:
    """Escape character data that also sits inside double quotes, leaving line breaks as they are.

    Examples
    --------
    >>> from vecscript._internal._escape import escape_quoted
    >>> escape_quoted('Fira "Sans" & Co')
    'Fira &quot;Sans&quot; &amp; Co'
    """
    return text.translate(_QUOTED_TABLE)


def quote_attribute(text: str) -> str:
    """*text* escaped and wrapped in the quotes it needs: double, or single when it holds a double quote.

    Examples
    --------
    >>> from vecscript._internal._escape import quote_attribute
    >>> print(quote_attribute("a<b"), quote_attribute('say "hi"'))
    "a&lt;b" 'say "hi"'
    """
    data = text.translate(_LINE_TABLE)
    if '"' not in data:
        return f'"{data}"'
    if "'" not in data:
        return f"'{data}'"
    return '"' + data.replace('"', "&quot;") + '"'
