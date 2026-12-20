"""
The letters, words and lines of a ``<text>``, and typing them out in place.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from copy import copy as shallow
from typing import TYPE_CHECKING, Any

from ...._internal._constants import FOLLOWERS, ISOLATED_LAYERS, PART_LAYER
from ...._internal._numbers import format_number
from ..animation import Set
from ._character import CharacterRange
from ._clusters import cluster_bounds
from ._isolate import HIDDEN, ISOLATION_HIDE, hidden, hide
from ._textlayout import Char, collect

if TYPE_CHECKING:
    from ..core import Element

__all__ = ["part_layers", "parts", "type_out"]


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
                span.add(Set(attribute_name="visibility", to="visible", begin=shown((first + start) / total),
                                fill="freeze"))
        first += count


_PLACEMENT = frozenset({"x", "y", "dx", "dy", "rotate", "textLength", "lengthAdjust", "id", "text-anchor"})
"""Attributes a part's layer does not copy: it places every character itself."""


def _own(element: Element) -> dict[str, Any]:
    """*element*'s attributes a part's layer keeps: its style, not where it placed the characters."""
    kept = {key: value if isinstance(value, str) else shallow(value) for key, value in element.attributes.items()
            if key not in _PLACEMENT}
    if element.__dict__.get(ISOLATION_HIDE):
        kept.pop("visibility", None)  # hidden for another range's layer, not by the author
    return kept


def part_layers(text: Element, ranges: Sequence[tuple[int, int]]) -> list[Element] | None:
    """Move each character range of *text* onto a small ``<text>`` of its own, placed right after *text*.

    Each layer holds only its characters, each at its laid-out position (explicit ``x``/``y``), in spans
    carrying the styles of the spans they came from, so the layers together look like the text and their
    size grows with the part, not the whole text. *text* keeps every character, hidden, so nothing moves.

    Returns
    -------
    list of Element or None
        One layer per range, in order; None when the text follows a path, which these layers cannot.
    """
    from ._spans import TSpan
    from ._text import Text

    chars = collect(text)
    if any(node.tag == "textPath" for char in chars for node in char.chain) or not ranges:
        return None
    boxes = text.glyph_boxes()  # type: ignore[attr-defined]
    layers: list[Element] = []
    for start, stop in ranges:
        layer = Text("", attributes=_own(text))
        layer.__dict__[PART_LAYER] = True
        run: TSpan | None = None
        chain: tuple[Element, ...] = ()
        xs: list[str] = []
        ys: list[str] = []
        angles: list[str] = []
        for char, box in zip(chars[start:stop], boxes[start:stop], strict=True):
            if run is None or char.chain != chain:
                if run is not None:
                    _place(run, xs, ys, angles)
                chain = char.chain
                style: dict[str, object] = {}
                for node in reversed(chain[:-1]):  # outermost span first, so inner ones win
                    style.update(_own(node))
                run = TSpan("", attributes=style)
                layer.add(run)
                xs, ys, angles = [], [], []
            run.children[0] = str(run.children[0]) + char.char if run.children else char.char
            xs.append(format_number(box.x))
            ys.append(format_number(box.y))
            angles.append(format_number(box.angle))
        if run is not None:
            _place(run, xs, ys, angles)
        layers.append(layer)
    first, last = min(start for start, _ in ranges), max(stop for _, stop in ranges)
    for (low, high), earlier in text.__dict__.get(ISOLATED_LAYERS, {}).items():  # a part wins over a range
        if max(low, first) < min(high, last):
            hide(earlier, max(low, first), min(high, last))
    hide(text, first, last)  # type: ignore[arg-type]
    parent = text.parent
    if parent is None:
        text.__dict__.setdefault(FOLLOWERS, []).extend(layers)
    else:
        at = parent.children.index(text) + 1
        parent.children[at:at] = layers
        for layer in layers:
            layer.parent = parent
    return layers


def _place(run: Element, xs: list[str], ys: list[str], angles: list[str]) -> None:
    """Pin each character of *run* where the text laid it out."""
    run.attributes["x"] = " ".join(xs)
    run.attributes["y"] = ys[0] if len(set(ys)) == 1 else " ".join(ys)
    if any(angle != "0" for angle in angles):
        run.attributes["rotate"] = " ".join(angles)
