"""
Guide lines of a document: :class:`Guide`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .._internal._drawable import Drawable
from ._constants import GUIDE_HORIZONTAL, GUIDE_VERTICAL

__all__ = ["Guide"]


@dataclass(frozen=True)
class Guide:
    """A guide line for lining things up in an editor, in the document's user units with y pointing down.

    Guides are not drawn. SVG files store them where Inkscape shows them
    (``<sodipodi:guide>``) and PowerPoint slides as slide guides (horizontal and
    vertical ones only); other formats leave them out.

    Parameters
    ----------
    x, y : float
        A point the line passes through.
    angle : float, optional
        Direction of the line in degrees, clockwise from the x axis: 0 is
        horizontal, 90 vertical. Defaults to 0.
    label : str, optional
        The name shown next to the guide. Defaults to None.
    color : str, optional
        Guide colour, as Inkscape writes it (``"#0000ff"``). Defaults to None.
    locked : bool, optional
        Whether the guide can be dragged. Defaults to False.

    See Also
    --------
    svgwriter.Document.guides : Read or replace a document's guides.

    Notes
    -----
    SVG files store guide positions from the bottom-left of the ``viewBox`` with y
    pointing up, and the orientation as the line's normal; reading and writing
    convert both, so guides line up with the drawing's own coordinates.

    Examples
    --------
    >>> from svgwriter import Guide
    >>> Guide.vertical(10).angle, Guide.horizontal(5, label="base").y
    (90.0, 5)
    """

    x: float
    y: float
    angle: float = GUIDE_HORIZONTAL
    label: str | None = None
    color: str | None = None
    locked: bool = False

    def __svgwriter__(self) -> Any:
        """The line through its point at its angle, labelled (``doc.add(guide)``, notebook display)."""
        from .._internal._handle_previews import guide_picture

        return guide_picture(self)

    _repr_svg_ = Drawable._repr_svg_
    _repr_png_ = Drawable._repr_png_


    @classmethod
    def horizontal(cls, y: float, **kwargs: object) -> Guide:
        """A horizontal guide at height *y*.

        Examples
        --------
        >>> from svgwriter import Guide
        >>> Guide.horizontal(20)
        Guide(x=0.0, y=20, angle=0.0, label=None, color=None, locked=False)
        """
        return cls(0.0, y, GUIDE_HORIZONTAL, **kwargs)  # type: ignore[arg-type]

    @classmethod
    def vertical(cls, x: float, **kwargs: object) -> Guide:
        """A vertical guide at *x*.

        Examples
        --------
        >>> from svgwriter import Guide
        >>> Guide.vertical(20).x
        20
        """
        return cls(x, 0.0, GUIDE_VERTICAL, **kwargs)  # type: ignore[arg-type]
