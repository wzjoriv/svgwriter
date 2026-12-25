"""
The frame of a place along an outline: its point, direction, normal and angle.
"""

from __future__ import annotations

import math
from typing import Any, NamedTuple

from ..._internal._pictured import Pictured
from ..transform.matrix import Point
from ..units.angles import Angle

__all__ = ["PathFrame"]


class PathFrame(NamedTuple):
    """Where a place along an outline is and which way the outline runs there.

    The tangent and the normal are at right angles; a shape turned by `angle` has its +x axis along
    the tangent and its -y axis (up, for text) along the normal.

    Parameters
    ----------
    point : Point
        The position on the outline.
    tangent : Point
        The unit direction of travel.
    normal : Point
        The unit normal: the tangent turned 90 degrees counter-clockwise on screen, to the left of the
        direction of travel (outwards on rectangles, circles and ellipses).
    angle : Angle
        The tangent's direction as the angle :meth:`~vecscript.model.elements.Transformable.rotate`
        takes: degrees from +x towards +y (clockwise on screen).

    See Also
    --------
    frame_at, frame_at_length : Read one.

    Examples
    --------
    >>> from vecscript.ops import frame_at_length
    >>> frame_at_length("M0 0 L0 10", 4)
    PathFrame(point=Point(x=0.0, y=4.0), tangent=Point(x=0.0, y=1.0), normal=Point(x=1.0, y=0.0), angle=Angle(value=90.0, unit='deg'))
    """

    point: Point
    tangent: Point
    normal: Point
    angle: Angle

    def __vecscript__(self) -> Any:
        """The point with the tangent and normal as arrows (``doc.add(frame)``, notebook display).

        Examples
        --------
        >>> from vecscript.ops import frame_at_length
        >>> frame_at_length("M0 0 L0 10", 4)._repr_svg_().startswith("<svg")
        True
        """
        from ..._internal._previews import path_frame_picture

        return path_frame_picture(self)

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_

    @classmethod
    def _of(cls, point: Point, tangent: Point) -> PathFrame:
        return cls(point, tangent, Point(tangent.y, 0.0 - tangent.x),
                   Angle(math.degrees(math.atan2(tangent.y, tangent.x)), "deg"))
