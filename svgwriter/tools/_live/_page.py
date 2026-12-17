"""
The live page: its files filled with the title, the state and the drawing's controls.
"""

from __future__ import annotations

from typing import Any

from .._assets import asset, fill

__all__ = ["page_style", "render_page"]

_PACKAGE = __name__.rpartition(".")[0]


def page_style() -> str:
    """The style sheet of the live page, from ``assets/page.css``."""
    return asset(_PACKAGE, "page.css")


def render_page(**fields: Any) -> str:
    """The live page: ``assets/page.html`` with *fields* in its ``{{ name }}`` places, and its style and script.

    Parameters
    ----------
    **fields
        The values for the placeholders of ``page.html`` other than ``style`` and ``script``: ``title``,
        ``layout``, ``fit``, ``backdrop``, ``backdrop_style``, ``build_hidden``, ``panel_hidden``, ``form``
        and ``state``.

    Returns
    -------
    str
        The whole HTML page.
    """
    return fill(asset(_PACKAGE, "page.html"), style=page_style(), script=asset(_PACKAGE, "page.js"), **fields)
