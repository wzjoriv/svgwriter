"""
The ``viewBox``/``preserveAspectRatio`` attribute group and positioning.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Literal

from ...._internal._constants import DEFAULT_FONT_SIZE, PERCENT
from ...._internal._render._layers import viewport_size
from ...attributes.descriptors import LengthAttr
from ...attributes.viewbox import PreserveAspectRatio, ViewBox
from ...pathdata.data import BBox
from ...units.lengths import Length, Unit
from ..core import Element

if TYPE_CHECKING:
    from ....types import Child, LengthLike, ViewBoxLike

__all__ = ["FitToViewBox", "Positioned", "positioned_bbox", "unsized_error", "user_units"]


def user_units(value: Any, element: Element | None = None, axis: Literal["x", "y", "xy"] = "x") -> float:
    """A length attribute in user units; unset counts as zero.

    ``em`` and ``ex`` use *element*'s computed ``font-size``; percentages resolve against its
    viewport (see ``viewport_size``): the width for ``"x"``, the height for ``"y"`` and the normalized
    diagonal for ``"xy"`` (radii), as SVG defines.

    Parameters
    ----------
    value : length or None
        A length value such as ``"1in"`` or a number.
    element : Element, optional
        The element the length belongs to. Defaults to None (the default font size, no viewport).
    axis : {"x", "y", "xy"}, optional
        Which viewport dimension a percentage refers to. Defaults to ``"x"``.

    Returns
    -------
    float
        The length in user units.

    Raises
    ------
    RelativeLengthError
        If the length is a percentage and *element* has no viewport.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements._behavior._viewport import user_units
    >>> user_units(None), user_units("1in")
    (0.0, 96.0)
    >>> doc = svg.Document(200, 100)
    >>> box = doc.rect(0, 0, 10, 10)
    >>> user_units("50%", box, "x"), user_units("50%", box, "y")
    (100.0, 50.0)
    """
    if value is None:
        return 0.0
    length = Length.from_string(value)
    if length.unit is Unit.PERCENT and element is not None:
        size = viewport_size(element)
        if size is not None:
            width, height = size
            extent = width if axis == "x" else height if axis == "y" else math.hypot(width, height) / math.sqrt(2)
            return length.value * extent / PERCENT
    if length.unit in (Unit.EM, Unit.EX) and element is not None:
        from ...._internal._typography._fonts import font_size

        return length.to_user_units(font_size=font_size(element.computed("font-size", DEFAULT_FONT_SIZE)))
    return length.to_user_units()


_GEOMETRY: tuple[str, ...] = ("x", "y", "width", "height", "cx", "cy", "r", "rx", "ry", "x1", "y1", "x2", "y2")


def unsized_error(element: Element, detail: str = "") -> Exception:
    """The error for reading a point or size of *element* when it has no box.

    Parameters
    ----------
    element : Element
        The element whose box is None.
    detail : str, optional
        Appended to the message. Defaults to "".

    Returns
    -------
    Exception
        A `RelativeLengthError` when a percentage without a viewport is the cause, else a ``TypeError``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements._behavior._viewport import unsized_error
    >>> type(unsized_error(svg.rect(0, 0, "50%", 4))).__name__, type(unsized_error(svg.group())).__name__
    ('RelativeLengthError', 'TypeError')
    """
    from ...._internal._errors import RelativeLengthError

    for node in element.iter():
        if viewport_size(node) is None:
            for name in _GEOMETRY:
                if "%" in str(node.attributes.get(name, "")):
                    return RelativeLengthError(
                        f"<{element.tag}> has no known size{detail}: {node.attributes[name]} needs a viewport to "
                        "resolve against; add it to a document with a width and height (or a viewBox), or give "
                        "absolute lengths")
    return TypeError(f"<{element.tag}> has no known size{detail}")


def positioned_bbox(element: Element, *, viewport: bool = True) -> BBox | None:
    """``x``/``y``/``width``/``height`` as a box, or ``None`` without a size.

    Parameters
    ----------
    element : Element
        An element with ``width`` and ``height`` attributes.
    viewport : bool, optional
        Whether percentages resolve against the element's viewport; a pattern tile's percentages
        refer to the painted shape instead. Defaults to True.

    Returns
    -------
    BBox or None
        The box, or None when a dimension is missing or a percentage that cannot be resolved.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements._behavior._viewport import positioned_bbox
    >>> positioned_bbox(svg.image("a.png", 1, 2, 3, 4))
    BBox(x=1.0, y=2.0, width=3.0, height=4.0)
    """
    width, height = element.get("width"), element.get("height")
    if width is None or height is None:
        return None
    if "%" in str(width) or "%" in str(height) or "%" in str(element.get("x")) or "%" in str(element.get("y")):
        if not viewport or viewport_size(element) is None:
            return None
    return BBox(user_units(element.get("x"), element, "x"), user_units(element.get("y"), element, "y"),
                user_units(width, element, "x"), user_units(height, element, "y"))


class FitToViewBox(Element):
    """Elements that establish a viewBox.

    Parameters
    ----------
    *args : Element or str
        Children.
    view_box : ViewBox, tuple or str, optional
        The ``viewBox``. Defaults to None.
    preserve_aspect_ratio : PreserveAspectRatio or str, optional
        How the view box fits the viewport. Defaults to None.
    **kwargs
        Passed on to the next base class.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.symbol(view_box=(0, 0, 10, 10)).view_box.width
    10
    """

    def __init__(
        self,
        *args: Child,
        view_box: ViewBoxLike | None = None,
        preserve_aspect_ratio: PreserveAspectRatio | str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        if view_box is not None:
            self.view_box = view_box  # type: ignore[assignment]
        self._assign(preserve_aspect_ratio=preserve_aspect_ratio)

    @property
    def view_box(self) -> ViewBox | None:
        """The ``viewBox`` as a :class:`~svgwriter.ViewBox`, or None; assign a tuple or string to set it.

        Examples
        --------
        >>> import svgwriter as svg
        >>> s = svg.symbol(view_box="0 0 4 2")
        >>> s.view_box.height
        2.0
        >>> _ = s.set("viewBox", (0, 0, 8, 4))
        >>> s.view_box.width
        8
        """
        raw = self.attributes.get("viewBox")
        if raw is None or isinstance(raw, ViewBox):
            return raw
        if isinstance(raw, str):
            return ViewBox.from_string(raw)
        return ViewBox(*raw)

    @view_box.setter
    def view_box(self, value: ViewBoxLike | None) -> None:
        if value is None:
            self.attributes.pop("viewBox", None)
        elif isinstance(value, str):
            self.attributes["viewBox"] = ViewBox.from_string(value)
        else:
            self.attributes["viewBox"] = ViewBox(*value)


class Positioned(Element):
    """``x``, ``y``, ``width`` and ``height`` keywords.

    Parameters
    ----------
    *args : Element or str
        Children.
    x, y : length, optional
        Position. Defaults to None.
    width, height : length, optional
        Size. Defaults to None.
    **kwargs
        Passed on to the next base class.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.image("a.png", 1, 2, 3, 4).width
    3.0
    """

    x: LengthAttr[None] = LengthAttr()
    y: LengthAttr[None] = LengthAttr()
    width: LengthAttr[None] = LengthAttr()
    height: LengthAttr[None] = LengthAttr()

    def __init__(
        self,
        *args: Child,
        x: LengthLike | None = None,
        y: LengthLike | None = None,
        width: LengthLike | None = None,
        height: LengthLike | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._assign(x=x, y=y, width=width, height=height)
