"""
Output bundles for the committed notebooks: PNG where GitHub's notebook preview cannot draw the SVG.
"""

from __future__ import annotations

import re
from typing import Any

from svgwriter._internal._drawable import shows_on_github

__all__ = ["github_view"]

SVG = "image/svg+xml"
PNG = "image/png"
HTML = "text/html"
TEXT = "text/plain"
PATH_REPR = re.compile(r"(Windows|Posix)Path\(")


def github_view(data: dict[str, Any]) -> dict[str, Any]:
    """*data* with only its PNG picture when GitHub would lose part of the SVG (filters, embedded images).

    The notebook build runs this on every output before it drops the PNG and HTML copies, so outputs GitHub
    draws correctly keep their SVG. Live Jupyter is unaffected and shows the SVG. Animated drawings keep the
    PNG of their first frame. The path that ``save`` returns, shown when a cell ends with it, is dropped: it
    differs from computer to computer and says nothing the code does not.

    Examples
    --------
    >>> bundle = {"image/svg+xml": '<svg><filter id="f"/></svg>', "image/png": "iVBO", "text/plain": "doc"}
    >>> sorted(github_view(bundle))
    ['image/png', 'text/plain']
    >>> github_view({"text/plain": "WindowsPath('poster.svg')"})
    {}
    """
    if set(data) == {TEXT} and PATH_REPR.match("".join(data[TEXT])):
        return {}
    markup = data.get(SVG)
    if markup is None or PNG not in data:
        return data
    if shows_on_github("".join(markup) if isinstance(markup, list) else str(markup)):
        return data
    return {kind: value for kind, value in data.items() if kind not in (SVG, HTML)}
