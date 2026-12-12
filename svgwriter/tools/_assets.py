"""
Read the HTML, CSS and JavaScript files the tools ship next to their code, once each.
"""

from __future__ import annotations

from functools import cache
from importlib import resources

from ._constants import ASSET_FOLDER

__all__ = ["asset"]


@cache
def asset(package: str, name: str) -> str:
    """Text of the file *name* in the ``assets`` folder of *package*.

    Parameters
    ----------
    package : str
        Dotted name of the package holding the folder, as in ``"svgwriter.tools._live"``.
    name : str
        File name inside the folder, such as ``"page.css"``.

    Returns
    -------
    str
        The file's text, with the final newline removed.

    Examples
    --------
    >>> asset("svgwriter.tools._live", "page.css").startswith(":root")
    True
    """
    text = (resources.files(package) / ASSET_FOLDER / name).read_text(encoding="utf-8")
    return text.removesuffix("\n")
