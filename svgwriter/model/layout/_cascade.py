"""
``Cascade``: children piled with a step between them, like cards or packages, optionally turned.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, ClassVar

from ..._internal._component import CHILD_STATES, component
from ..._internal._constants import DEFAULT_PRECISION
from ..elements.core import Element
from ..pathdata.data import BBox
from ._constants import CASCADE_OFFSET, SEED_RANGE, TOLERANCE
from ._layout import Layout
from ._lengths import resolve
from ._sizing import constrain, prepare

if TYPE_CHECKING:
    from ...document import Document
    from ...types import Child, LayoutLength

__all__ = ["Cascade"]

TURN = "_cascade_turn"
"""The instance field holding the angle a cascade turned a child by, so arranging again turns only the rest."""


def _angles(rotate: float | tuple[float, float]) -> float | tuple[float, float]:
    if isinstance(rotate, (int, float)):
        return float(rotate)
    if isinstance(rotate, str) or len(rotate) != 2:
        raise ValueError(f"rotate is an angle or a (min, max) pair of angles, got {rotate!r}")
    low, high = float(rotate[0]), float(rotate[1])
    if low > high:
        raise ValueError(f"rotate's minimum ({low}) cannot exceed its maximum ({high})")
    return low, high


@component("cascade")
class Cascade(Layout):
    """Children piled one over the next with a step between them, like a fanned deck of cards or a stack of parcels.

    Each child's center sits `offset` further than the one before; later children paint over earlier
    ones, or under them with `reverse`. `rotate` turns every child by one angle, or each by its own
    angle picked at random in a range (the same angles every time for one `seed`). See :class:`Layout`
    for `padding`, the size options and the box parameters (`fill`, `stroke`, `corner_radius`, `shadow`).

    Parameters
    ----------
    *children : Element
        The content, first at the start of the pile.
    offset : (length, length), optional
        Step from one child's center to the next, right and down; negative steps pile up or left.
        Defaults to ``(8, 8)``.
    reverse : bool, optional
        Paint earlier children over later ones, so the first child is on top. Defaults to False.
    rotate : float or (float, float), optional
        Angle in degrees (clockwise) every child turns by about its center, or a ``(min, max)`` range
        each child's angle is picked from. Defaults to 0.
    seed : int, optional
        Seed of the random angles. Defaults to None: the cascade picks one and keeps it, so the
        angles stay put across arrangements and saved files.
    **kwargs
        `padding`, `width`, `height`, the box parameters and ``<g>`` attributes.

    Raises
    ------
    ValueError
        For a `rotate` range whose minimum exceeds its maximum, or an `offset` that is not two lengths.

    Notes
    -----
    The cascade sets its children's drawing order; :meth:`~svgwriter.Element.to_front` on one of them
    lasts until it arranges again.

    Examples
    --------
    >>> import svgwriter as svg
    >>> cards = [svg.rect(0, 0, 40, 60, rx=4, fill=color) for color in ("tomato", "gold", "teal")]
    >>> deck = svg.Cascade(*cards, offset=(12, 4))
    >>> deck.bbox
    BBox(x=0.0, y=0.0, width=64.0, height=68.0)

    A pile of parcels, each turned a little, the first on top:

    >>> parcels = [svg.rect(0, 0, 30, 20, fill="peru", stroke="saddlebrown") for _ in range(4)]
    >>> pile = svg.Cascade(*parcels, offset=(0, -12), rotate=(-8, 8), seed=3, reverse=True)
    >>> _ = pile.settle()
    >>> pile.children[-1] is parcels[0], pile.seed
    (True, 3)
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "offset": ("offset", CASCADE_OFFSET), "reverse": ("reverse", False), "rotate": ("rotate_children", 0.0),
        "seed": ("seed", None)}

    def __init__(
        self,
        *children: Child | Document,
        offset: tuple[LayoutLength, LayoutLength] = CASCADE_OFFSET,
        reverse: bool = False,
        rotate: float | tuple[float, float] = 0.0,
        seed: int | None = None,
        **kwargs: Any,
    ) -> None:
        self.offset = offset
        self.reverse = reverse
        self.rotate_children = rotate
        self._seed = random.randrange(SEED_RANGE) if seed is None else int(seed)
        super().__init__(*children, **kwargs)

    @property
    def offset(self) -> tuple[LayoutLength, LayoutLength]:
        """Step from one child's center to the next, right and down.

        Examples
        --------
        >>> import svgwriter as svg
        >>> deck = svg.Cascade(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10))
        >>> deck.offset = (20, 0)
        >>> deck.bbox.width
        30.0
        """
        return self._offset

    @offset.setter
    def offset(self, value: Sequence[LayoutLength]) -> None:
        if isinstance(value, str) or len(value) != 2:
            raise ValueError(f"offset is an (x, y) pair, got {value!r}")
        for part in value:
            resolve(part)
        self._offset = (value[0], value[1])

    @property
    def reverse(self) -> bool:
        """Whether earlier children paint over later ones (the first on top).

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
        >>> deck = svg.Cascade(a, b)
        >>> deck.reverse = True
        >>> _ = deck.settle()
        >>> deck.children[-1] is a
        True
        """
        return self._reverse

    @reverse.setter
    def reverse(self, value: bool) -> None:
        self._reverse = bool(value)

    @property
    def rotate_children(self) -> float | tuple[float, float]:
        """The angle every child turns by, or the ``(min, max)`` range of their random angles (the `rotate` argument).

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.rect(0, 0, 10, 10)
        >>> deck = svg.Cascade(card)
        >>> deck.rotate_children = 90
        >>> _ = deck.settle()
        >>> card.matrix.map(0, 0)
        Point(x=10.0, y=0.0)
        """
        return self._rotate

    @rotate_children.setter
    def rotate_children(self, value: float | tuple[float, float]) -> None:
        self._rotate = _angles(value)

    @property
    def seed(self) -> int:
        """The seed of the random angles (the one given, or the one the cascade picked).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Cascade(seed=7).seed
        7
        """
        return self._seed

    @seed.setter
    def seed(self, value: int) -> None:
        self._seed = int(value)

    def angles(self, count: int) -> list[float]:
        """The angles of the first *count* children, in layout order.

        Parameters
        ----------
        count : int
            How many.

        Returns
        -------
        list of float
            Degrees, clockwise, to the decimals an SVG file is written with, so a saved cascade
            reopens to the same digits.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Cascade(rotate=5).angles(2)
        [5.0, 5.0]
        >>> low, high = -10, 10
        >>> all(low <= angle <= high for angle in svg.Cascade(rotate=(low, high)).angles(5))
        True
        """
        rotate = self._rotate
        if not isinstance(rotate, tuple):
            return [round(rotate, DEFAULT_PRECISION)] * count
        pick = random.Random(self._seed)
        return [round(pick.uniform(*rotate), DEFAULT_PRECISION) for _ in range(count)]

    def arrange(self, children: list[Element], width: float | None, height: float | None) -> tuple[float, float]:
        """Pile the children, each center `offset` past the one before, and return the pile's size.

        Parameters
        ----------
        children : list of Element
            The flowing children, in layout order.
        width, height : float or None
            The content box's fixed size, or None.

        Returns
        -------
        (float, float)
            The content's width and height.

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
        >>> _ = svg.Cascade(a, b, offset=(-5, 0)).settle()
        >>> a.bbox.x, b.bbox.x
        (5.0, 0.0)
        """
        scale = self._scale
        step = (resolve(self._offset[0], scale), resolve(self._offset[1], scale))
        placed: list[tuple[Element, BBox, float, float]] = []
        for index, (child, angle) in enumerate(zip(children, self.angles(len(children)), strict=True)):
            prepare(child, (width, height))
            self._turn(child, angle)
            box = self.box_of(child)
            box = constrain(child, box, (width, height), scale, self.sizing)
            placed.append((child, box, index * step[0] - box.width / 2, index * step[1] - box.height / 2))
        if not placed:
            return width or 0.0, height or 0.0
        left = min(x for _, _, x, _ in placed)
        top = min(y for _, _, _, y in placed)
        right = max(x + box.width for _, box, x, _ in placed)
        bottom = max(y + box.height for _, box, _, y in placed)
        for child, _, x, y in placed:
            self.put(child, x=x - left, y=y - top)
        self._paint_in_order(children)
        return (right - left if width is None else width, bottom - top if height is None else height)

    def _turn(self, child: Element, angle: float) -> None:
        delta = angle - child.__dict__.get(TURN, 0.0)
        if abs(delta) <= TOLERANCE:
            return
        child.rotate(delta, about="center")  # type: ignore[attr-defined]
        object.__setattr__(child, TURN, angle)

    def _paint_in_order(self, children: list[Element]) -> None:
        wanted = children[::-1] if self._reverse else children
        laid = {id(item) for item in children}
        drawn = [child for child in self.children if id(child) in laid]
        if any(a is not b for a, b in zip(drawn, wanted, strict=True)):
            for child in wanted:
                child.to_front()


def _turn_state(child: Element) -> Any:
    return child.__dict__.get(TURN)


def _apply_turn(child: Element, state: Any) -> None:
    if not isinstance(state, (int, float)) or isinstance(state, bool):
        raise TypeError("a saved cascade turn is an angle")
    object.__setattr__(child, TURN, float(state))


CHILD_STATES["turn"] = (_turn_state, _apply_turn)
