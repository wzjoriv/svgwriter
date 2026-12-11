"""
The video element: footage placed in a drawing, shown by one of its frames.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...model.elements.structure import Image
from .footage import Footage

if TYPE_CHECKING:
    from ...types import LengthLike, PathLike, PointLike

__all__ = ["Video"]


class Video(Image):
    """Footage placed in a drawing like an :class:`~svgwriter.Image`, showing its frame at *at* seconds.

    Parameters
    ----------
    source : Footage, str or os.PathLike
        The footage, or a video file to open as :class:`~svgwriter.Footage`.
    x, y : length or point, optional
        Top-left corner; a point fills both. Defaults to None.
    width, height : length, optional
        Display size. Defaults to the frame size.
    at : float, optional
        Seconds into the footage of the frame shown (the poster). Defaults to 0.0.
    **kwargs
        Any other :class:`~svgwriter.Image` argument or SVG attribute.

    Attributes
    ----------
    footage : Footage
        The footage shown.

    See Also
    --------
    Footage : The frames themselves.

    Notes
    -----
    Every format draws the poster frame, as an ``<image>``; saved and opened again, the element is an
    :class:`~svgwriter.Image`.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> footage = svg.Footage.from_array(np.zeros((6, 9, 16, 3)), fps=3)
    >>> doc = svg.Document(32, 18)
    >>> video = doc.add(svg.Video(footage, 8, 4, at=1.0))
    >>> video.tag, video.width, video.footage is footage
    ('image', 16.0, True)
    >>> doc.add(footage).height
    9.0
    """

    def __init__(self, source: Footage | PathLike, x: LengthLike | PointLike | None = None, y: LengthLike | None = None,
                 width: LengthLike | None = None, height: LengthLike | None = None, *, at: float = 0.0,
                 **kwargs: Any) -> None:
        footage = source if isinstance(source, Footage) else Footage(source)
        super().__init__(footage._array_at(at), x, y, width, height, **kwargs)
        self.__dict__["_footage"] = footage

    @property
    def footage(self) -> Footage:
        """The footage shown."""
        return self.__dict__["_footage"]  # type: ignore[no-any-return]
