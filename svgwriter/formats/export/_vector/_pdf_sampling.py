"""
Image smoothing in PDF files: ``/Interpolate`` on the image XObjects skia writes, from each image's ``image-rendering``.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from ....document import Document

__all__ = ["image_sampling", "with_sampling"]


def image_sampling(documents: Iterable[Document]) -> dict[bytes, list[bool]]:
    """Whether each image of the pages is smoothed, keyed by the pixels skia embeds for it.

    Parameters
    ----------
    documents : iterable of Document
        The pages being exported.

    Returns
    -------
    dict of bytes to list of bool
        A digest of an image's ``uint8`` RGB pixels mapped to, for each image with those pixels in
        drawing order, True when a browser smooths it and False when it is pixelated.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._vector._pdf_sampling import image_sampling
    >>> doc = svg.Document(4, 4)
    >>> _ = doc.add(svg.Image(np.zeros((2, 2, 3)), image_rendering="pixelated"))
    >>> list(image_sampling([doc]).values())
    [[False]]
    """
    from ...._internal._render._layers import pixelated
    from ....model.elements.structure import Image
    from ._pdf_cmyk import _digest

    found: dict[bytes, list[bool]] = {}
    for document in documents:
        for element in document.root.iter():
            pixels = element.pixels if isinstance(element, Image) and element.has_pixels else None
            if pixels is None:
                continue
            rgb = np.clip(np.rint(pixels.rgba()[..., :3] * 255.0), 0, 255).astype(np.uint8)
            found.setdefault(_digest(rgb), []).append(not pixelated(element))
    return found


def with_sampling(data: bytes, sampling: dict[bytes, list[bool]]) -> bytes:
    """*data* with ``/Interpolate`` set on every RGB image stream that *sampling* knows.

    Parameters
    ----------
    data : bytes
        A PDF file.
    sampling : dict of bytes to list of bool
        From :func:`image_sampling`. Image streams with the same pixels take its values in
        order; past the end of a list, they take its value when all its images agree.

    Returns
    -------
    bytes
        The file, unchanged when no image matches.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> doc = svg.Document(40, 40)
    >>> _ = doc.add(svg.Image(np.eye(4)[..., None].repeat(3, 2), 0, 0, 40, 40, image_rendering="pixelated"))
    >>> b"/Interpolate false" in doc.export("pdf")
    True
    """
    from ._pdf_cmyk import _digest, _embedded_rgb
    from ._pdf_objects import Name, Stream, _objects
    from ._pdf_rewrite import object_spans, rebuilt, stream_object

    if not sampling:
        return data
    spans, objects = object_spans(data), _objects(data)
    replaced: dict[int, bytes] = {}
    met: dict[bytes, int] = {}
    for number, value in objects.items():
        if (number not in spans or not isinstance(value, Stream) or value.info.get("Subtype") != "Image"
                or value.info.get("ColorSpace") != Name("DeviceRGB")):
            continue
        rgb = _embedded_rgb(value)
        key = _digest(rgb) if rgb is not None else b""
        flags = sampling.get(key, [])
        index = met[key] = met.get(key, -1) + 1
        smooth = flags[index] if index < len(flags) else flags[0] if flags and len(set(flags)) == 1 else None
        if smooth is not None:
            replaced[number] = stream_object({**value.info, "Interpolate": smooth}, value.raw, compress=False)
    return rebuilt(data, spans, replaced, []) if replaced else data
