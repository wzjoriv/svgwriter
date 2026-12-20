"""
PDF soft masks (``/SMask`` in an ``/ExtGState``) read as SVG ``<mask>`` elements.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

import numpy as np

from ...._internal._constants import XLINK_HREF
from ....model.transform.matrix import Matrix
from ._constants import IDENTITY_MATRIX, MASK_LUMA, TRANSFER_TOLERANCE
from ._pdf_functions import pdf_function
from ._pdf_objects import Stream, _resolve

if TYPE_CHECKING:
    from ....model.elements.core import Element
    from ._pdf_painter import _Painter

__all__ = ["soft_mask"]


def soft_mask(painter: _Painter, value: Any) -> Element | None:
    """The ``<mask>`` a soft-mask dictionary describes, in page coordinates, or None for ``/None``.

    Parameters
    ----------
    painter : _Painter
        The painter running the content; its current transform places the mask group.
    value : object
        The ``/SMask`` entry: a mask dictionary or the name ``None``.

    Returns
    -------
    Mask or None
        A luminance mask; for ``/Alpha`` masks and inverting transfer functions (``/TR``) the mask
        content is repainted in white or black so that its luminance carries the mask.

    Notes
    -----
    A transfer function is applied only when it inverts (maps 0 to 1 and 1 to 0); other transfer
    functions are read as the identity. The backdrop color ``/BC`` is taken as black.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._vector._pdf_read import read_pdf
    >>> doc = svg.Document(40, 40)
    >>> fade = svg.LinearGradient(svg.Stop(0, "white"), svg.Stop(1, "black"))
    >>> _ = doc.rect(0, 0, 40, 40, fill="red", mask=svg.Mask(svg.Rect(0, 0, 40, 40, fill=fade)))
    >>> "<mask" in read_pdf(doc.export("pdf")).to_string()
    True
    """
    from ....model.elements.paint import Mask
    from ....model.elements.shapes import Rect
    from ._pdf_painter import _Painter
    from ._reading import to_elements

    info = _resolve(painter.objects, value)
    group = _resolve(painter.objects, info.get("G")) if isinstance(info, dict) else None
    if not isinstance(group, Stream) or group.info.get("Subtype") != "Form":
        return None
    inner = _Painter(painter.objects, painter.state.ctm)
    inner.page, inner.base, inner.depth = painter.page, painter.base, painter.depth + 1
    inner.form(group, {})
    content = to_elements(inner.shapes)
    alpha = str(info.get("S", "")) == "Alpha"
    inverted = _inverts(painter.objects, info.get("TR"))
    box = _region(painter, group, inverted)
    mask = Mask(mask_units="userSpaceOnUse", x=box[0], y=box[1], width=box[2] - box[0], height=box[3] - box[1])
    if inverted:
        mask.add(Rect(*box[:2], box[2] - box[0], box[3] - box[1], fill="white"))
    paint = _black_alpha if inverted and alpha else _black_luminance if inverted else _white_alpha if alpha else None
    for element in content:
        if paint is not None:
            _repaint(element, paint)
        mask.add(element)
    return mask


def _inverts(objects: dict[int, Any], value: Any) -> bool:
    """Whether the transfer function *value* maps 0 to 1 and 1 to 0."""
    function = pdf_function(objects, _resolve(objects, value)) if value is not None else None
    if function is None:
        return False
    try:
        low, high = function([0.0])[0], function([1.0])[0]
    except (ValueError, TypeError, IndexError, ZeroDivisionError):
        return False
    return abs(low - 1) <= TRANSFER_TOLERANCE and abs(high) <= TRANSFER_TOLERANCE


def _region(painter: _Painter, group: Stream, inverted: bool) -> tuple[float, float, float, float]:
    """``(left, top, right, bottom)`` of the mask: the group's box on the page, or the page when inverted."""
    if inverted and painter.page:
        xs = [args[0] for op, args in painter.page if op in ("M", "L")]
        ys = [args[1] for op, args in painter.page if op in ("M", "L")]
        return min(xs), min(ys), max(xs), max(ys)
    box = [float(v) for v in _resolve(painter.objects, group.info.get("BBox")) or [0, 0, 0, 0]]
    matrix = painter.state.ctm @ Matrix(*map(float, _resolve(painter.objects, group.info.get("Matrix"))
                                             or IDENTITY_MATRIX))
    corners = [matrix.map(x, y) for x in (box[0], box[2]) for y in (box[1], box[3])]
    xs, ys = [x for x, _ in corners], [y for _, y in corners]
    return min(xs), min(ys), max(xs), max(ys)


def _white_alpha(rgb: np.ndarray, alpha: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return np.ones_like(rgb), alpha


def _black_alpha(rgb: np.ndarray, alpha: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return np.zeros_like(rgb), alpha


def _black_luminance(rgb: np.ndarray, alpha: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return np.zeros_like(rgb), alpha * (rgb @ np.asarray(MASK_LUMA, np.float32))[..., None]


Repaint = Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]


def _repaint(element: Any, paint: Repaint) -> None:
    """Repaint *element* and everything inside it with *paint*, which maps RGB and alpha arrays to new ones."""
    from ....model.color.color import Color
    from ....model.elements.core import Element
    from ....model.elements.structure import Pixels

    for node in element.iter():
        if node.tag == "image" and node.pixels is not None:
            rgba = node.to_array(mode="rgba")
            rgb, alpha = paint(rgba[..., :3], rgba[..., 3:])
            node.attributes[XLINK_HREF] = Pixels.from_array(np.concatenate([rgb, alpha], axis=2))
            continue
        for name, opacity in (("fill", "fill-opacity"), ("stroke", "stroke-opacity"), ("stop-color", "stop-opacity")):
            value = node.attributes.get(name)
            if isinstance(value, Element):
                _repaint(value, paint)
                continue
            if value is None or str(value) == "none":
                continue
            color = value if isinstance(value, Color) else Color.from_string(str(value))
            rgb, alpha = paint(np.asarray([[color.r, color.g, color.b]], np.float32),
                               np.asarray([[float(node.attributes.get(opacity, 1.0))]], np.float32))
            node.attributes[name] = Color(*(float(v) for v in rgb[0])).hex
            if float(alpha[0, 0]) < 1:
                node.attributes[opacity] = round(float(alpha[0, 0]), 4)
