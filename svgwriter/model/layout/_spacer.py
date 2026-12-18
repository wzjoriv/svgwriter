"""
The ``Spacer`` that fills a stack's free space.
"""

from __future__ import annotations

from typing import Any

from ..._internal._component import component, keeps_constructor
from ..elements import Group
from ._constants import SPACER_GROW

__all__ = ["Spacer"]


@component("spacer")
class Spacer(Group):
    """Flexible empty space in a stack: spacers share the free space along the main axis.

    Parameters
    ----------
    grow : float, optional
        This spacer's share relative to the other spacers. Defaults to 1.

    Notes
    -----
    A stack with spacers fills its fixed size, so its ``justify`` has nothing left to
    distribute. In the output a spacer is an empty ``<g/>``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> a, b = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
    >>> _ = svg.HStack(a, svg.Spacer(), b, width=100)
    >>> b.bbox.x
    90.0
    """

    def __init__(self, grow: float = SPACER_GROW, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.grow = grow

    def to_params(self) -> dict[str, Any] | None:
        """The current share, as the constructor takes it (saved in files).

        Returns
        -------
        dict or None
            ``{"grow": ...}``; None for a subclass with its own constructor.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Spacer(2).to_params()
        {'grow': 2.0}
        """
        return {"grow": self.grow} if keeps_constructor(self) else None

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
