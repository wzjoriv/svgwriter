"""
CMYK images kept as their own ink in a CMYK TIFF wherever they show unchanged, one image pixel to one page pixel.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

import numpy as np

from ...._internal._constants import XLINK_HREF
from ._constants import CODE_SPAN, IMAGE_RENDERING_NEAREST

if TYPE_CHECKING:
    from ....document import Document
    from ....model.elements.structure import Image

__all__ = ["exact_images"]


def exact_images(document: Document, options: dict[str, Any], rendered: np.ndarray, separated: np.ndarray,
                 target: Any) -> np.ndarray:
    """*separated* with every page pixel that shows one CMYK image pixel unchanged set to that pixel's ink.

    A second render draws each CMYK image as codes numbering its pixels. A page pixel holding a
    code, where the normal render shows exactly that image pixel's preview, is the image pixel
    itself: not blended with a neighbor by scaling or rotation, nor covered or faded by anything
    else. Those take the image's own ink; everything else keeps its separation.

    Parameters
    ----------
    document : Document
        The document being exported.
    options : dict
        The rasterize options of the export.
    rendered : numpy.ndarray
        The ``(H, W, 4)`` uint8 sRGB render.
    separated : numpy.ndarray
        The ``(H, W, 4)`` uint8 CMYK separation of *rendered*.
    target : OutputProfile
        The CMYK press profile.

    Returns
    -------
    numpy.ndarray
        The separation with the images' ink put back.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from lcms2 import Profile, spaces
    >>> press = Profile.from_space(spaces.cmyk).to_bytes()
    >>> ink = np.array([[[0.1, 0.2, 0.3, 0.4]]])
    >>> doc = svg.Document(1, 1)
    >>> _ = doc.add(svg.Image(svg.Color(ink, space="cmyk"), 0, 0, 1, 1))
    >>> from svgwriter._internal._codecs._tiff import decode_tiff
    >>> decode_tiff(doc.export("tiff", icc=press))[0].tolist()
    [[[26, 51, 77, 102]]]
    """
    from ....model.elements.structure import Image

    images, inks, previews = [], [], []
    total = 0
    for element in document.root.iter():
        ink = _press_ink(element, target) if isinstance(element, Image) else None
        if ink is None or total + ink.shape[0] * ink.shape[1] >= CODE_SPAN:
            continue
        rgba = element.to_array(mode="rgba")
        preview = np.clip(np.rint(rgba * 255.0), 0, 255).astype(np.uint8)
        preview[rgba[..., 3] < 1.0] = 0
        images.append(element)
        inks.append(ink.reshape(-1, 4))
        previews.append(preview.reshape(-1, 4))
        total += ink.shape[0] * ink.shape[1]
    if not images:
        return separated
    from ...._internal._codecs._rgba import to_uint8

    with _coded(images):
        codes = to_uint8(document.rasterize(**options)).astype(np.uint32)
    index = ((codes[..., 0] << 16) | (codes[..., 1] << 8) | codes[..., 2]).astype(np.int64) - 1
    index[(codes[..., 3] != 255) | (index < 0) | (index >= total)] = -1
    ink_table, preview_table = np.concatenate(inks), np.concatenate(previews)
    candidate = index >= 0
    source = index[candidate]
    shown = (rendered[candidate] == preview_table[source]).all(axis=-1)
    exact = np.array(separated)
    rows, columns = np.nonzero(candidate)
    exact[rows[shown], columns[shown]] = ink_table[source[shown]]
    return exact


def _press_ink(image: Image, target: Any) -> np.ndarray | None:
    """The ink of *image* as ``(H, W, 4)`` uint8 when it is CMYK for *target*'s press, else None."""
    from ...._internal._color._transforms import profile_key

    if not image.has_pixels:
        return None
    pixels = image.pixels
    space = pixels.color.space
    if not (space.device and space.size == 4) or space.profile is not None and space.key != profile_key(target.profile):
        return None
    return np.clip(np.rint(np.asarray(pixels.to_array(), float) * 255.0), 0, 255).astype(np.uint8)


@contextmanager
def _coded(images: list[Image]) -> Iterator[None]:
    """Draw each image as opaque codes numbering its pixels from 1, sampled without blending."""
    from ....model.elements.structure import Pixels

    saved = [(image.attributes.get(XLINK_HREF), image.attributes.get("image-rendering")) for image in images]
    start = 1
    try:
        for image in images:
            rows, columns = image.pixels.shape  # type: ignore[union-attr]
            codes = np.arange(start, start + rows * columns, dtype=np.uint32).reshape(rows, columns)
            start += rows * columns
            channels = np.stack([codes >> 16, (codes >> 8) & 0xFF, codes & 0xFF], axis=-1) / 255.0
            image.attributes[XLINK_HREF] = Pixels(channels)
            image.attributes["image-rendering"] = IMAGE_RENDERING_NEAREST
        yield
    finally:
        for image, (href, rendering) in zip(images, saved, strict=True):
            image.attributes[XLINK_HREF] = href
            if rendering is None:
                image.attributes.pop("image-rendering", None)
            else:
                image.attributes["image-rendering"] = rendering
