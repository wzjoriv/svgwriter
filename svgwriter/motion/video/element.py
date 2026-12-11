"""
The video element: footage placed in a drawing, shown by one of its frames.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...model.elements.structure import Image
from ._constants import IMAGE_HREF
from .footage import Footage

if TYPE_CHECKING:
    from ...types import LengthLike, PathLike, PointLike

__all__ = ["Video"]


class Video(Image):
    """Footage placed in a drawing like an :class:`~svgwriter.Image`, showing its frame at *time* seconds.

    Parameters
    ----------
    source : Footage, str or os.PathLike
        The footage, or a video file to open as :class:`~svgwriter.Footage`.
    x, y : length or point, optional
        Top-left corner; a point fills both. Defaults to None.
    width, height : length, optional
        Display size. Defaults to the frame size.
    time : float, optional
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
    Every format draws the frame shown, as an ``<image>``; saved and opened again, the element is an
    :class:`~svgwriter.Image`. In a scene, set :attr:`time` in ``update`` to play the footage in the video.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> footage = svg.Footage.from_array(np.zeros((6, 9, 16, 3)), fps=3)
    >>> doc = svg.Document(32, 18)
    >>> video = doc.add(svg.Video(footage, 8, 4, time=1.0))
    >>> video.tag, video.width, video.footage is footage
    ('image', 16.0, True)
    >>> video.time = 1.5
    >>> doc.add(footage).height
    9.0
    """

    def __init__(self, source: Footage | PathLike, x: LengthLike | PointLike | None = None, y: LengthLike | None = None,
                 width: LengthLike | None = None, height: LengthLike | None = None, *, time: float = 0.0,
                 **kwargs: Any) -> None:
        footage = source if isinstance(source, Footage) else Footage(source)
        super().__init__(footage._array_at(time), x, y, width, height, **kwargs)
        self.__dict__["_footage"] = footage
        self.__dict__["_time"] = float(time)

    @property
    def footage(self) -> Footage:
        """The footage shown."""
        return self.__dict__["_footage"]  # type: ignore[no-any-return]

    @property
    def time(self) -> float:
        """Seconds into the footage of the frame shown; assigning one shows that frame.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> video = svg.Video(svg.Footage.from_array(np.linspace(0, 1, 5)[:, None, None] * np.ones((5, 2, 2)), fps=1))
        >>> video.time = 4
        >>> video.time, float(video.rgba()[0, 0, 0])
        (4.0, 1.0)
        """
        return self.__dict__["_time"]  # type: ignore[no-any-return]

    @time.setter
    def time(self, value: float) -> None:
        self.attributes[IMAGE_HREF] = Image(self.footage._array_at(value)).pixels
        self.__dict__["_time"] = float(value)
