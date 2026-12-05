"""
The letters, words and lines of a ``<text>``, and typing them out in place.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from ...._internal._constants import ISOLATED_LAYERS
from ..animation import Set
from ._character import CharacterRange
from ._clusters import cluster_bounds
from ._isolate import HIDDEN, hidden
from ._textlayout import Char, collect

if TYPE_CHECKING:
    from ..core import Element

__all__ = ["parts", "type_out"]


def _starts_line(char: Char) -> bool:
    """Whether *char* opens a span placed on its own (``x`` or ``y`` set), as each line of a text block does."""
    return any(char.local[id(node)] == 0 and (node.get("x") is not None or node.get("y") is not None)
               for node in char.chain[:-1])


def parts(text: Element, by: str) -> list[tuple[int, int]]:
    """Character ranges ``[start, stop)`` of *text*, one per ``"letter"``, ``"word"`` or ``"line"``.

    Spaces belong to no part. A letter is a grapheme cluster, so an accent stays with its letter; a line
    starts at each span placed with its own ``x`` or ``y``.
    """
    chars = collect(text)
    runs: list[list[int]] = [[]]  # unbroken stretches of non-space characters of one line
    for index, char in enumerate(chars):
        if char.char == " ":
            if by != "line" and runs[-1]:
                runs.append([])
        else:
            if index and runs[-1] and _starts_line(char):
                runs.append([])
            runs[-1].append(index)
    spans = [(run[0], run[-1] + 1) for run in runs if run]
    if by != "letter":
        return spans
    bounds = cluster_bounds("".join(char.char for char in chars))
    return [(start, stop) for start, stop in zip(bounds, bounds[1:], strict=False)
            if any(first <= start < last for first, last in spans)]


def type_out(texts: Sequence[Element], shown: Callable[[float], float]) -> None:
    """Hide each letter of *texts* and of their range layers, showing it at ``shown(fraction)`` seconds.

    *fraction* is the letter's place among all the character positions of *texts* in turn, spaces
    included, from 0 for the first. Every letter is wrapped in place in a hidden ``<tspan>`` holding a
    ``<set>``, so the texts keep their spans, styles and layers. Letters already hidden are left alone.
    """
    counts = [len(collect(text)) for text in texts]
    first, total = 0, sum(counts)
    for text, count in zip(texts, counts, strict=True):
        letters = parts(text, "letter")
        for copy in [text, *text.__dict__.get(ISOLATED_LAYERS, {}).values()]:
            chars = collect(copy)
            for start, stop in reversed(letters):
                if any(hidden(char) for char in chars[start:stop]):
                    continue
                span = CharacterRange(copy, start, stop).wrap(visibility=HIDDEN)  # type: ignore[arg-type]
                span.append(Set(attribute_name="visibility", to="visible", begin=shown((first + start) / total),
                                fill="freeze"))
        first += count
