"""
What an ``feImage`` links to: embedded pixels for pictures and files, the element itself, or a URL.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

import numpy as np

from ..core import Element

if TYPE_CHECKING:
    from ..structure import Pixels

__all__ = ["image_link"]


def image_link(source: object) -> Pixels | Element | str:
    """The ``xlink:href`` of an ``feImage`` showing *source*.

    Parameters
    ----------
    source : Image, numpy.ndarray, str, os.PathLike or Element
        A picture, pixel array, local file, URL or element.

    Returns
    -------
    Pixels, Element or str
        Embedded pixels for pictures, local files and ``data:`` URIs; the element for any other
        element; the URL otherwise.

    Raises
    ------
    TypeError
        If `source` is none of these.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.model.elements.filters._sources import image_link
    >>> image_link(np.zeros((2, 2)))
    Pixels(2x2, channels=1, opaque=True)
    >>> image_link("https://example.com/a.png")
    'https://example.com/a.png'
    """
    from ..structure import Image

    if isinstance(source, Image):
        return source.pixels if source.pixels is not None else str(source.get("xlink:href"))
    if isinstance(source, np.ndarray):
        return Image(source).pixels  # type: ignore[return-value]
    if isinstance(source, (str, os.PathLike)):
        if os.path.isfile(source):
            return Image.open(source).pixels  # type: ignore[return-value]
        linked = Image(str(source))
        return linked.pixels if linked.pixels is not None else str(source)
    if isinstance(source, Element):
        return source
    raise TypeError(f"Filter.from_image() takes an Image, a pixel array, a path or URL, or an element, "
                    f"not {type(source).__name__}")
