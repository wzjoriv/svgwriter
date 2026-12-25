"""
How a stack shares its main axis: free-space distribution and narrowing of text blocks that do not fit.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

from ..pathdata.data import BBox
from ._constants import CENTER, END, SPACE_AROUND, SPACE_BETWEEN, SPACE_EVENLY, START, TOLERANCE
from ._measure import _child_bbox, resizable, resize
from ._sizing import constrain, explicit, limits, wraps

if TYPE_CHECKING:
    from ...types import SizingMode

__all__ = ["SLOT_EXTRA", "StackFlow", "distribution"]

SLOT_EXTRA = "_layout_slot_extra"


def distribution(justify: str, free: float, count: int) -> tuple[float, float]:
    """Leading space and extra space between items for *justify* (negative free space falls back like CSS)."""
    if free < 0 and justify in (SPACE_BETWEEN, SPACE_AROUND, SPACE_EVENLY):
        justify = START if justify == SPACE_BETWEEN else CENTER
    if justify == CENTER:
        return free / 2, 0.0
    if justify == END:
        return free, 0.0
    if justify == SPACE_BETWEEN:
        return 0.0, free / (count - 1) if count > 1 else 0.0
    if justify == SPACE_AROUND:
        return free / count / 2, free / count
    if justify == SPACE_EVENLY:
        return free / (count + 1), free / (count + 1)
    return 0.0, 0.0


class StackFlow:
    """The steps of a stack's layout that fit children to the main axis: wrapping, narrowing and totaling."""

    __slots__ = ()

    axis: ClassVar[int]

    def _wrap_to_siblings(self, entries: list[list[Any]], given: tuple[float | None, float | None], scale: float,
                          measure: SizingMode) -> None:
        """In a column sized by its content, wrap text blocks to the widest other child instead of widening it."""
        wrapping = [entry for entry in entries
                    if entry[1] is not None and wraps(entry[0]) and not explicit(entry[0], 0)]
        others = [entry[1].width for entry in entries if entry[1] is not None and not wraps(entry[0])]
        if not wrapping or not others:
            return
        room = max(others)
        for entry in wrapping:
            if entry[1].width > room + TOLERANCE:
                floor = entry[0]._narrowest(0)
                entry[1] = constrain(entry[0], entry[1], given, scale, measure, (max(room, floor), None))

    def _content(self, entries: list[list[Any]], gap: float) -> float:
        main = self.axis
        lengths = [0.0 if box is None else (box.width, box.height)[main] for _, box, _ in entries]
        lengths = [length + child.__dict__.get(SLOT_EXTRA, 0.0) for (child, _, _), length in zip(entries, lengths,
                                                                                                   strict=True)]
        return sum(lengths) + gap * max(len(entries) - 1, 0)

    def _flex(self, entries: list[list[Any]], free: float, given: tuple[float | None, float | None], scale: float,
              measure: SizingMode) -> None:
        """Narrow text blocks into the room when the content is longer than the stack (*free* negative)."""
        main = self.axis
        for child, _, _ in entries:
            child.__dict__.pop(SLOT_EXTRA, None)
        if free >= -TOLERANCE:
            return
        narrowing = [entry for entry in entries if entry[1] is not None and wraps(entry[0])]
        room = {}
        for entry in narrowing:
            length = (entry[1].width, entry[1].height)[main]
            floor = max(entry[0]._narrowest(main), limits(entry[0], main, given[main], scale)[0])
            room[id(entry[0])] = max(length - floor, 0.0)
        total = sum(room.values())
        if total <= TOLERANCE:
            return
        take = min(-free, total)
        for entry in narrowing:
            self._lengthen(entry, -take * room[id(entry[0])] / total, given, measure)

    def _lengthen(self, entry: list[Any], amount: float, given: tuple[float | None, float | None],
                  measure: SizingMode) -> None:
        if abs(amount) <= TOLERANCE:
            return
        main = self.axis
        child, box = entry[0], entry[1]
        if not resizable(child):
            object.__setattr__(child, SLOT_EXTRA, amount)
            return
        length = (box.width, box.height)[main] + amount
        sides: list[float | None] = [None, None]
        sides[main] = length
        resize(child, box, sides[0], sides[1])
        measured = _child_bbox(child, measure) if wraps(child) else None
        entry[1] = measured if measured is not None else BBox(
            box.x, box.y, *((length, box.height) if main == 0 else (box.width, length)))
