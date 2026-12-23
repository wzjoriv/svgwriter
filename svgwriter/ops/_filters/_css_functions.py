"""
CSS filter functions (``blur(2px)``, ``drop-shadow(...)``, ``grayscale(50%)``) as ``<filter>`` elements on a
render copy, so renderers that read only SVG filters draw them as browsers do.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from ..._internal._constants import CONTAINERS, NONE, PERCENT
from ..._internal._presets import FILTERS
from ...model.attributes.cascade import computed
from ...model.color.color import Color
from ...model.elements.structure import Defs, Group
from ...model.units.lengths import Length, Unit
from .._constants import CSS_FILTER_FUNCTION_RE, CSS_FILTER_PRESETS, CSS_FILTER_WRAPPED, CSS_SHADOW_SIGMA

if TYPE_CHECKING:
    from ...model.elements import Filter
    from ...model.elements.core import Element

__all__ = ["css_filters", "filter_steps"]

URL = "url"
FILTER = "filter"
DROP_SHADOW = "drop-shadow"
BLUR = "blur"
HUE_ROTATE = "hue-rotate"
ZERO_ANGLE = "0deg"
SHADOW_LENGTHS = (2, 3)


def css_filters(root: Element) -> None:
    """Replace every CSS filter function list under *root* by ``<filter>`` elements, in place.

    The new filters go into a ``<defs>`` of *root* (when it holds children), where color resolution reaches
    them. One function becomes the element's filter; a list applies in order, so each further function filters a
    group wrapped around the previous result, and the transform, clip, mask and opacity move to the outermost
    group. An invalid list is dropped, as CSS ignores the declaration.

    Parameters
    ----------
    root : Element
        A render copy whose styles are already presentation attributes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._filters._css_functions import css_filters
    >>> group = svg.Group(svg.Rect(0, 0, 4, 4, filter="blur(2px) grayscale(50%)"))
    >>> css_filters(group)
    >>> wrapper = group[0]
    >>> wrapper.tag, wrapper[0].tag, wrapper.get("filter") is not None
    ('g', 'rect', True)
    """
    defs: Defs | None = None
    for element in list(root.iter()):
        value = element.attributes.get(FILTER)
        if not isinstance(value, str):
            continue
        steps = filter_steps(value, element)
        if steps is None:
            continue
        del element.attributes[FILTER]
        if not steps:
            continue
        if defs is None and root.tag in CONTAINERS:
            defs = Defs()
            root.add(defs)
        for step in steps:
            if defs is not None and not isinstance(step, str):
                defs.add(step)
        _chain(element, steps)


def filter_steps(value: str, element: Element) -> list[Filter | str] | None:
    """The filters of a CSS filter list, in order; None when *value* is ``none`` or one ``url()``.

    Parameters
    ----------
    value : str
        The ``filter`` property.
    element : Element
        The element it filters; ``drop-shadow()`` without a color takes its ``color``.

    Returns
    -------
    list of Filter or str, or None
        A new ``<filter>`` per function and the ``url(...)`` text of each reference; an empty list
        when the value is not a valid filter list.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._filters._css_functions import filter_steps
    >>> rect = svg.Rect(0, 0, 4, 4)
    >>> [step.children[0].tag for step in filter_steps("blur(1px)", rect)]
    ['feGaussianBlur']
    >>> filter_steps("url(#soft)", rect) is None, filter_steps("blur(-1px)", rect)
    (True, [])
    """
    text = value.strip()
    if not text or text == NONE:
        return None
    steps: list[Filter | str] = []
    position = 0
    while position < len(text):
        found = CSS_FILTER_FUNCTION_RE.match(text, position)
        if found is None:
            return []
        name, argument = found.group(1).lower(), found.group(2).strip()
        position = found.end()
        if name == URL:
            steps.append(found.group(0).strip())
            continue
        try:
            steps.append(_function(name, argument, element))
        except (KeyError, ValueError):
            return []
    if len(steps) == 1 and isinstance(steps[0], str):
        return None
    return steps


def _function(name: str, argument: str, element: Element) -> Filter:
    """The ``<filter>`` of one CSS filter function; KeyError or ValueError when it is not valid."""
    preset, default = CSS_FILTER_PRESETS[name]
    make = FILTERS.get(preset)
    argument = argument or default
    if name == DROP_SHADOW:
        return _shadow(make, argument, element)
    if name == BLUR:
        sigma = _length(argument)
        if sigma < 0:
            raise ValueError(f"negative blur({argument})")
        return make(sigma)
    if name == HUE_ROTATE:
        return make(argument if argument.strip("+-0.") else ZERO_ANGLE)
    amount = float(argument[:-1]) / PERCENT if argument.endswith("%") else float(argument)
    if amount < 0:
        raise ValueError(f"negative amount in {name}({argument})")
    return make(amount)


def _shadow(make: Callable[..., Filter], argument: str, element: Element) -> Filter:
    """``drop-shadow(<color>? <dx> <dy> <blur>?)``, the color before or after the lengths."""
    words = _words(argument)
    flags = [_is_length(word) for word in words]
    lengths = [word for word, length in zip(words, flags, strict=True) if length]
    colors = [word for word, length in zip(words, flags, strict=True) if not length]
    if len(lengths) not in SHADOW_LENGTHS or len(colors) > 1 or (colors and not (flags[0] ^ flags[-1])):
        raise ValueError(f"drop-shadow({argument}) is not <color>? <dx> <dy> <blur>?")
    dx, dy, *rest = (_length(word) for word in lengths)
    blur = rest[0] if rest else 0.0
    if blur < 0:
        raise ValueError(f"negative blur in drop-shadow({argument})")
    color = colors[0] if colors else str(computed(element, "color", "black", []))
    Color.from_string(color)
    return make(dx, dy, blur=blur * CSS_SHADOW_SIGMA, color=color, role=None)


def _words(text: str) -> list[str]:
    """*text* split at spaces outside parentheses."""
    words: list[str] = []
    depth = start = 0
    for index, character in enumerate(text + " "):
        depth += (character == "(") - (character == ")")
        if character.isspace() and depth == 0:
            if index > start:
                words.append(text[start:index])
            start = index + 1
    return words


def _is_length(word: str) -> bool:
    try:
        _length(word)
    except ValueError:
        return False
    return True


def _length(word: str) -> float:
    """A CSS length in user units; a percentage is not one here."""
    length = Length.from_string(word)
    if length.unit is Unit.PERCENT:
        raise ValueError(f"{word} is not a length")
    return length.to_user_units()


def _chain(element: Element, steps: list[Filter | str]) -> None:
    """Filter *element* by *steps* in order, wrapping it in a group per further step; the root filters its content."""
    if element.parent is None:
        content = Group()
        for child in [child for child in element if not isinstance(child, str)]:
            element.remove(child)
            content.add(child)
        element.add(content)
        element = content
    _apply(element, steps[0])
    outer = element
    for step in steps[1:]:
        wrapper = Group()
        for name in CSS_FILTER_WRAPPED:
            if name in outer.attributes:
                wrapper.attributes[name] = outer.attributes.pop(name)
        parent = outer.parent
        assert parent is not None
        index = next(i for i, child in enumerate(parent) if child is outer)
        parent.remove(outer)
        parent.insert(index, wrapper)
        wrapper.add(outer)
        _apply(wrapper, step)
        outer = wrapper


def _apply(element: Element, step: Filter | str) -> None:
    if isinstance(step, str):
        element.attributes[FILTER] = step
    else:
        element.filter = step  # type: ignore[attr-defined]
