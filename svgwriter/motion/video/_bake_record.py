"""
Recording Python motion for baking: each element's state at every sample time, and the copies the baked document is built from.

Elements are keyed by identity, except those a component draws: a redraw makes new ones each time, so they are
keyed by where they sit in the component (part name, else tag and position among siblings of that tag).
"""

from __future__ import annotations

from collections.abc import Hashable, Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ..._internal._parts import PARTS
from ...model.attributes.names import PRESENTATION_ATTRIBUTES
from ...model.attributes.style import Style
from ...model.attributes.values import format_value
from ...model.elements.animation import AnimationElement
from ...model.elements.core import Element

if TYPE_CHECKING:
    from ...model.transform.matrix import Matrix

__all__ = ["Key", "Record", "Tape", "label", "walk"]

Key = Hashable


@dataclass(frozen=True)
class Record:
    """One element at one moment: attribute and property values as text, transform, text nodes and parent."""

    values: dict[str, str]
    loose: str
    matrix: Matrix | None
    text: tuple[str, ...]
    parent: Key | None
    previous: Key | None


def walk(element: Element) -> Iterator[Element]:
    """*element* and its descendants in document order, leaving out animation elements."""
    yield element
    for child in element.children:
        if isinstance(child, Element) and not isinstance(child, AnimationElement):
            yield from walk(child)


def label(element: Element) -> str:
    """``<tag#id>`` for messages."""
    return f"<{element.tag}{'#' + element.id if element.id else ''}>"


def _transform_attribute(element: Element) -> str | None:
    return getattr(type(element), "_transform_attribute", None)


def _drawn(element: Element) -> bool:
    """Whether *element* is a component that draws its content (and so replaces it on every redraw)."""
    return bool(getattr(type(element), "parameters", None)) and callable(getattr(type(element), "draw", None))


def _step(element: Element, parent: Element) -> Key:
    """Where *element* sits in *parent*: its part name, else its tag and position among siblings of that tag."""
    for name, part in parent.__dict__.get(PARTS, {}).items():
        if part is element:
            return name
    count = 0
    for child in parent.children:
        if child is element:
            break
        if isinstance(child, Element) and child.tag == element.tag:
            count += 1
    return element.tag, count


class _Keys:
    """Keys of the elements of one capture, memoized."""

    def __init__(self) -> None:
        self.found: dict[int, tuple[Key, bool]] = {}

    def __call__(self, element: Element) -> Key:
        return self.lookup(element)[0]

    def lookup(self, element: Element) -> tuple[Key, bool]:
        """The key of *element* and whether its descendants are drawn by a component."""
        known = self.found.get(id(element))
        if known is not None:
            return known
        parent = element.parent
        if parent is None:
            key: Any = id(element)
            inside = False
        else:
            parent_key, inside = self.lookup(parent)
            key = (parent_key, _step(element, parent)) if inside else id(element)
        result = (key, inside or _drawn(element))
        self.found[id(element)] = result
        return result


def _record(element: Element, parent: Key | None, previous: Key | None) -> Record:
    skip = {"style", _transform_attribute(element)}
    values = {name: format_value(value) for name, value in element.attributes.items() if name not in skip}
    style = element.attributes.get("style")
    declarations = Style(str(style)) if style is not None else Style()
    loose = []
    for name, value in declarations.items():
        if name in PRESENTATION_ATTRIBUTES:
            values[name] = str(value)
        else:
            loose.append(f"{name}:{value}")
    matrix = element.matrix if _transform_attribute(element) else None  # type: ignore[attr-defined]
    text = tuple(child for child in element.children if isinstance(child, str))
    return Record(values, ";".join(loose), matrix, text, parent, previous)


class Tape:
    """Every element's record at every sample, and baked copies of the elements, by key.

    Parameters
    ----------
    root : Element
        The top of what is recorded: a document's root, or one component.
    """

    def __init__(self, root: Element) -> None:
        self.top = root
        self.frames: list[dict[Key, Record]] = []
        self.elements: dict[Key, Element] = {}
        self.baked: dict[Key, Element] = {}
        self.added: list[tuple[Key, Element]] = []
        self.root: Element | None = None

    def capture(self) -> None:
        """Record the current state under the root as the next frame."""
        records: dict[Key, Record] = {}
        previous: dict[Key, Key] = {}
        keys = _Keys()
        for element in walk(self.top):
            key = keys(element)
            parent = keys(element.parent) if element is not self.top and element.parent is not None else None
            records[key] = _record(element, parent, previous.get(parent) if parent is not None else None)
            if parent is not None:
                previous[parent] = key
            if key in self.elements:
                continue
            self.elements[key] = element
            if not self.frames and self.root is None:
                self.root = self._copy(element, keys)
            elif self.frames and key not in self.baked and parent in self.baked:
                self.added.append((key, self._copy(element, keys)))
        self.frames.append(records)

    def _copy(self, element: Element, keys: _Keys) -> Element:
        from ...model.layout._pass import settle

        settle(element)
        copy = element.clone()
        for original, duplicate in zip(walk(element), walk(copy), strict=True):
            self.baked.setdefault(keys(original), duplicate)
            if getattr(type(duplicate), "_arranges_children", False):
                # Keep the recorded arrangement: laying the copy out again would move what the animations
                # describe and rebuild generated parts (wrapped text lines) that they are attached to.
                object.__setattr__(duplicate, "_arranging", True)
        return copy

    def place(self) -> None:
        """Put the copies of elements that appeared after the first frame into the baked tree."""
        for key, copy in self.added:
            first = next(frame[key] for frame in self.frames if key in frame)
            parent = self.baked[first.parent]  # type: ignore[index]
            index = 0
            if first.previous is not None and first.previous in self.baked:
                sibling = self.baked[first.previous]
                index = next(i for i, child in enumerate(parent.children) if child is sibling) + 1
            parent.insert(index, copy)

    def series(self, key: Key) -> tuple[list[Record], list[bool]]:
        """The element's record at every frame, held over the frames where it is absent, and its presence."""
        present = [key in frame for frame in self.frames]
        first = next(frame[key] for frame in self.frames if key in frame)
        held, last = [], first
        for frame in self.frames:
            last = frame.get(key, last)
            held.append(last)
        return held, present

    def inherited(self, index: int, key: Key | None, name: str) -> str | None:
        """The value of property *name* an element would inherit at frame *index*, from its recorded ancestors."""
        frame = self.frames[index]
        while key is not None and key in frame:
            record = frame[key]
            if name in record.values:
                return record.values[name]
            key = record.parent
        return None
