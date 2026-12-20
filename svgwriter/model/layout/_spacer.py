"""
The ``Spacer`` that fills a stack's free space.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..._internal._component import component, keeps_constructor
from ..elements import Group
from ._constants import SPACER_GROW
from ._lengths import resolve

if TYPE_CHECKING:
    from ...types import LayoutLength

__all__ = ["Spacer"]


@component("spacer")
class Spacer(Group):
    """Empty space in a stack: flexible by default, or a fixed size with `width` and `height`.

    Flexible spacers share the free space along the main axis.

    Parameters
    ----------
    grow : float, optional
        This spacer's share relative to the other spacers. Defaults to 1.
    width, height : length, optional
        A fixed size. Along the stack's main axis it makes the spacer a fixed gap (no longer flexible);
        across the axis it makes the stack at least that thick. Defaults to None (no size).

    Notes
    -----
    A stack with flexible spacers fills its fixed size, so its ``justify`` has nothing left to
    distribute. In the output a spacer is an empty ``<g/>``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> a, b = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
    >>> _ = svg.HStack(a, svg.Spacer(), b, width=100)
    >>> b.bbox.x
    90.0

    A fixed spacer is a gap of its own size:

    >>> c = svg.rect(0, 0, 10, 10)
    >>> _ = svg.HStack(svg.rect(0, 0, 10, 10), svg.Spacer(width=25), c)
    >>> c.bbox.x
    35.0
    """

    def __init__(self, grow: float = SPACER_GROW, *, width: LayoutLength | None = None,
                 height: LayoutLength | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.grow = grow
        self.width = width
        self.height = height

    def to_params(self) -> dict[str, Any] | None:
        """The current share, as the constructor takes it (saved in files).

        Returns
        -------
        dict or None
            ``{"grow": ...}`` plus the fixed `width` and `height` that are set; None for a subclass with its own
            constructor.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Spacer(2).to_params()
        {'grow': 2.0}
        """
        if not keeps_constructor(self):
            return None
        sizes = {name: value for name in ("width", "height") if (value := getattr(self, name)) is not None}
        return {"grow": self.grow, **sizes}

    @property
    def grow(self) -> float:
        """Share of the free space, relative to the other spacers.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Spacer(2).grow
        2.0
        """
        return self._grow

    @grow.setter
    def grow(self, value: float) -> None:
        if value < 0:
            raise ValueError(f"a spacer's grow cannot be negative, got {value}")
        self._grow = float(value)

    @property
    def width(self) -> LayoutLength | None:
        """Fixed width, or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Spacer(width=12).width
        12
        """
        return self._width

    @width.setter
    def width(self, value: LayoutLength | None) -> None:
        if value is not None:
            resolve(value)
        self._width = value

    @property
    def height(self) -> LayoutLength | None:
        """Fixed height, or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Spacer(height=8).height
        8
        """
        return self._height

    @height.setter
    def height(self, value: LayoutLength | None) -> None:
        if value is not None:
            resolve(value)
        self._height = value
