"""
Fetching font files by URL into the font registry; the one asynchronous step text has in the browser.
"""

from __future__ import annotations

import importlib
import sys
from typing import Final

__all__ = ["fetch"]

BROWSER_PLATFORM: Final = "emscripten"
JS_MODULE: Final = "js"


async def _download(url: str) -> bytes:
    """The bytes at *url*: through the browser's ``fetch`` in Pyodide, else urllib on a worker thread."""
    if sys.platform == BROWSER_PLATFORM:
        response = await importlib.import_module(JS_MODULE).fetch(url)
        if not response.ok:
            raise OSError(f"could not fetch the font {url}: HTTP {response.status}")
        return (await response.arrayBuffer()).to_bytes()
    import asyncio
    import urllib.request

    def read() -> bytes:
        with urllib.request.urlopen(url) as response:  # noqa: S310 - the caller names the font to load
            return response.read()

    return await asyncio.to_thread(read)


async def fetch(*urls: str, name: str | None = None, replace: bool = False) -> list[str]:
    """Download font files and register their families, as ``svg.registry.font`` does with files.

    In the browser text has no installed fonts to fall back on, and a page cannot read a URL synchronously, so
    this is how a font reaches text there: await it once, then draw as usual. Elsewhere it downloads with urllib.

    Parameters
    ----------
    *urls : str
        Addresses of ``.ttf``, ``.otf``, ``.ttc`` or ``.otc`` files; in the browser they follow the page's
        cross-origin rules.
    name : str, optional
        One family name for every face. Defaults to None, which uses the family stored in each file.
    replace : bool, optional
        Replace a family registered under the same name. Defaults to False.

    Returns
    -------
    list of str
        The family names, for ``font_family``.

    Raises
    ------
    OSError
        If a file cannot be downloaded.
    ValueError
        If a download is not a font, or a family is taken and *replace* is False.

    See Also
    --------
    svgwriter.registry.font : Register font files already on disk or in memory.

    Examples
    --------
    >>> import svgwriter as svg
    >>> # families = await svg.fonts.fetch("https://example.com/Brand-Regular.ttf")
    >>> # svg.text("Hi", x=0, y=20, font_family=families[0])
    >>> callable(svg.fonts.fetch)
    True
    """
    import asyncio

    from ..._internal._presets import FONTS

    blobs = await asyncio.gather(*(_download(url) for url in urls))
    return FONTS(*blobs, name=name, replace=replace)
