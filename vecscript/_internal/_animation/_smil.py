"""
SMIL evaluation: a static copy of a document with every animation applied at one moment.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from ..._internal._constants import NUMBER_RE
from .._constants import ANIMATED_DEFAULTS, EPSILON, HOVER_STYLE, MOUSE_OUT, MOUSE_OVER, PLAY_HOOK
from .._numbers import clamp01
from ._easing import spline_progress
from ._pointer import hit
from ._timing import Fired, bubbling, expand, iteration, timing

if TYPE_CHECKING:
    from ...document import Document
    from ...model.elements.core import Element
    from ...model.transform.matrix import Matrix
    from ...types import EventLike, PointLike

    EventPlace = Element | str | PointLike | None

__all__ = ["add_values", "blend", "is_timed", "snapshot", "state_at"]


def _values(animation: Element, base: Any) -> list[str]:
    values = animation.get("values")
    if values is not None:
        return [v.strip() for v in str(values).split(";") if v.strip()]
    start, stop, by = animation.get("from"), animation.get("to"), animation.get("by")
    first = str(start) if start is not None else ("" if base is None else str(base))
    if stop is not None:
        return [first, str(stop)]
    if by is not None:
        return [first, add_values(first, str(by))]
    return [first]


def _numbers(text: str) -> list[float]:
    return [float(v) for v in NUMBER_RE.findall(text)]


def add_values(a: str, b: str) -> str:
    left, right = _numbers(a), _numbers(b)
    if len(left) != len(right):
        return b
    sums = iter(x + y for x, y in zip(left, right, strict=True))
    return NUMBER_RE.sub(lambda match: f"{next(sums):g}", a)


def _mode(animation: Element) -> str:
    mode = animation.get("calcMode", "linear")
    return str(getattr(mode, "value", mode))


def _paced_keys(values: list[str]) -> list[float]:
    """Key times proportional to the distance between neighboring values (colors in RGB, numbers in space)."""
    from ...model.color.color import as_color

    def point(text: str) -> list[float]:
        try:
            color = as_color(text)
        except ValueError:
            return _numbers(text)
        return [color.r, color.g, color.b]

    points = [point(v) for v in values]
    steps = [math.dist(a, b) if len(a) == len(b) else 0.0 for a, b in zip(points, points[1:], strict=False)]
    total = sum(steps)
    if total <= EPSILON:
        return [i / (len(values) - 1) for i in range(len(values))]
    keys = [0.0]
    for step in steps:
        keys.append(keys[-1] + step / total)
    return keys


def _splines(animation: Element) -> list[tuple[float, float, float, float]]:
    text = animation.get("keySplines")
    if text is None:
        return []
    found = [_numbers(part) for part in str(text).split(";") if part.strip()]
    return [(s[0], s[1], s[2], s[3]) for s in found if len(s) == 4]


def _segment(animation: Element, values: list[str], p: float) -> tuple[str, str, float]:
    """The two neighboring values and the local fraction between them at progress *p*."""
    if len(values) == 1:
        return values[0], values[0], 0.0
    mode = _mode(animation)
    discrete = mode == "discrete"
    times = animation.get("keyTimes")
    keys = [float(v) for v in str(times).split(";")] if times is not None else None
    if mode == "paced":
        keys = _paced_keys(values)
    elif keys is None or len(keys) != len(values):
        keys = ([i / len(values) for i in range(len(values))] if discrete
                else [i / (len(values) - 1) for i in range(len(values))])
    index = max(i for i, key in enumerate(keys) if key <= p + EPSILON) if p >= keys[0] else 0
    if discrete or index >= len(values) - 1:
        return values[index], values[index], 0.0
    span = keys[index + 1] - keys[index]
    fraction = (p - keys[index]) / span if span else 0.0
    splines = _splines(animation) if mode == "spline" else []
    if index < len(splines):
        fraction = spline_progress(splines[index], fraction)
    return values[index], values[index + 1], fraction


def blend(a: str, b: str, fraction: float) -> str:
    """Interpolate two attribute texts: colors, number lists (units kept), else a discrete switch."""
    from ...model.color.color import as_color
    from ...ops.interpolate import interpolate

    if fraction == 0:
        return a
    try:
        return interpolate(as_color(a), as_color(b), clamp01(fraction)).hex  # type: ignore[no-any-return]
    except ValueError:
        pass
    left, right = _numbers(a), _numbers(b)
    if left and len(left) == len(right):
        mixed = iter(x + (y - x) * fraction for x, y in zip(left, right, strict=True))
        return NUMBER_RE.sub(lambda m: f"{next(mixed):.6g}", a)
    return a if fraction < 0.5 else b


def _target(animation: Element, root: Element) -> Element | None:
    href = animation.get("xlink:href") or animation.get("{http://www.w3.org/1999/xlink}href")
    if href:
        return root.get_element_by_id(str(href).lstrip("#"))
    return animation.parent


def _transform_matrix(kind: str, numbers: list[float]) -> Matrix:
    from ...model.transform.matrix import IDENTITY, Matrix

    padded = [*numbers, 0.0, 0.0, 0.0]
    if kind == "translate":
        return Matrix.translate(padded[0], padded[1] if len(numbers) > 1 else 0.0)
    if kind == "scale":
        return Matrix.scale(padded[0], padded[1] if len(numbers) > 1 else padded[0])
    if kind == "rotate":
        return Matrix.rotate(padded[0], about=(padded[1], padded[2]))
    if kind == "skewX":
        return Matrix.skew_x(padded[0])
    if kind == "skewY":
        return Matrix.skew_y(padded[0])
    return IDENTITY


def _accumulated(animation: Element, value: str, values: list[str], repeats: int) -> str:
    """*value* plus *repeats* times the last value, for ``accumulate="sum"``."""
    if not repeats or str(animation.get("accumulate", "none")) != "sum" or not values:
        return value
    last = _numbers(values[-1])
    if not last:
        return value
    return add_values(value, " ".join(f"{repeats * number:g}" for number in last))


def _apply(animation: Element, target: Element, p: float, motions: dict[int, tuple[Element, Matrix]],
           repeats: int = 0) -> None:
    from ...model.attributes.names import svg_name

    tag = animation.tag
    if tag == "animateMotion":
        _motion(animation, target, p, motions)
        return
    name = svg_name(str(animation.get("attributeName", "")))
    if tag == "animateTransform":
        kind = str(animation.get("type", "translate"))
        values = _values(animation, "0")
        a, b, fraction = _segment(animation, values, p)
        moved = _transform_matrix(kind, _numbers(_accumulated(animation, blend(a, b, fraction), values, repeats)))
        sum_mode = str(animation.get("additive", "replace")) == "sum"
        if sum_mode and "_matrix_3d" in target.__dict__:
            target.apply(moved, local=True)  # type: ignore[attr-defined]  # keeps the 3D transform
            return
        target.matrix = (target.matrix @ moved) if sum_mode else moved  # type: ignore[attr-defined]
        return
    base = target.get(name)
    if base is None:
        from ...model.attributes.cascade import computed

        base = computed(target, name, ANIMATED_DEFAULTS.get(name))
    if tag == "set":
        target.set(name, str(animation.get("to", base)))
        return
    values = _values(animation, base)
    a, b, fraction = _segment(animation, values, p)
    value = _accumulated(animation, blend(a, b, fraction), values, repeats)
    if str(animation.get("additive", "replace")) == "sum" and base is not None:
        value = add_values(str(base), value)
    target.set(name, value)


def _motion(animation: Element, target: Element, p: float, motions: dict[int, tuple[Element, Matrix]]) -> None:
    """Record *animation*'s supplemental motion for *target*; it goes on top of every other transform."""
    from ...model.transform.matrix import Matrix
    from ...ops.measure import at_length, length, tangent_at_length

    data = _motion_path(animation)
    if data is None:
        return
    total = length(data)
    points = animation.get("keyPoints")
    if points is not None:
        a, b, fraction = _segment(animation, [v.strip() for v in str(points).split(";") if v.strip()], p)
        p = float(blend(a, b, fraction))
    point = at_length(data, p * total)
    rotate = str(animation.get("rotate", "0"))
    angle = 0.0
    if rotate in ("auto", "auto-reverse"):
        tangent = tangent_at_length(data, p * total)
        angle = math.degrees(math.atan2(tangent.y, tangent.x)) + (180.0 if rotate == "auto-reverse" else 0.0)
    elif _numbers(rotate):
        angle = _numbers(rotate)[0]
    motions[id(target)] = (target, Matrix.translate(point.x, point.y) @ Matrix.rotate(angle))


def _motion_path(animation: Element) -> Any:
    from ...model.pathdata.data import PathData

    for child in animation:
        if child.tag == "mpath":
            href = child.get("xlink:href") or child.get("{http://www.w3.org/1999/xlink}href")
            referenced = animation.root.get_element_by_id(str(href).lstrip("#")) if href else None
            if referenced is not None and hasattr(referenced, "outline"):
                return referenced.outline()
    if animation.get("path") is not None:
        return PathData(str(animation.get("path")))
    points = _values(animation, "0,0")
    pairs = [_numbers(v) for v in points]
    pairs = [pair for pair in pairs if len(pair) >= 2]
    if len(pairs) < 2:
        return None
    return PathData("M" + " L".join(f"{x:g} {y:g}" for x, y, *_ in pairs))


def _fired(events: Iterable[tuple[EventPlace, EventLike, float]], original: Element, root: Element) -> list[Fired]:
    """*events* as :class:`Fired` on the copy *root* of *original*, with registered names turned into SVG events."""
    from ...model.elements.core import Element
    from .._errors import UnknownNameError
    from .._presets import EVENTS

    copies: dict[int, Element] = {}
    found = []
    pointer: tuple[Element, ...] = ()
    for where, event, moment in sorted(events, key=lambda item: float(item[2])):
        name = str(getattr(event, "name", event))
        try:
            token = EVENTS.get(name).svg_event
        except UnknownNameError:
            if not name.startswith("accessKey("):
                raise
            token = name
        path: tuple[Element, ...] | None
        if where is None:
            path = None
        elif isinstance(where, str):
            element = root.get_element_by_id(where.lstrip("#"))
            if element is None:
                raise KeyError(f"no element with id {where!r} for event {name!r}")
            path = bubbling(element)
        elif isinstance(where, Element):
            if not copies:
                copies = {id(a): b for a, b in zip(original.iter(), root.iter(), strict=True)}
            element = copies.get(id(where))
            if element is None:
                raise ValueError(f"event {name!r} happens on an element that is not in this document")
            path = bubbling(element)
        else:
            x, y = where
            path = hit(root, float(x), float(y))
            if token == MOUSE_OUT:
                if pointer and pointer[0] is not path[0]:
                    found.append(Fired(pointer, MOUSE_OUT, float(moment)))
                found.append(Fired(path, MOUSE_OUT, float(moment)))
                pointer = ()
                continue
            if path[0] is not (pointer[0] if pointer else None):
                # The pointer moved onto another element: the old one sees it leave, the new one enter.
                if pointer:
                    found.append(Fired(pointer, MOUSE_OUT, float(moment)))
                found.append(Fired(path, MOUSE_OVER, float(moment)))
                pointer = path
            if token in (MOUSE_OVER, MOUSE_OUT):
                continue
        if token:
            found.append(Fired(path, token, float(moment)))
    return expand(found)


def _hover(root: Element, events: list[Fired], time: float) -> None:
    """Give each element under the pointer at *time* its ``interact.hover`` style."""
    for node in root.iter():
        style = node.__dict__.get(HOVER_STYLE)
        if not style:
            continue
        over = [f.time for f in events if f.event == MOUSE_OVER and f.time <= time and f.reaches(node)]
        out = [f.time for f in events if f.event == MOUSE_OUT and f.time <= time and f.reaches(node)]
        if over and max(over) > max(out, default=-math.inf):
            for name, value in style.items():
                node.set(name, value)


def snapshot(document: Document, time: float,
             events: Iterable[tuple[EventPlace, EventLike, float]] = ()) -> Document:
    """A copy of *document* with every SMIL animation applied at *time* seconds and then removed.

    Supports ``<animate>``, ``<set>``, ``<animateColor>``, ``<animateTransform>``
    and ``<animateMotion>`` (``path``, ``values`` or ``<mpath>``, ``rotate``)
    with plain clock ``begin``/``dur``/``end``, ``repeatCount``, ``repeatDur``,
    ``fill="freeze"``, ``values``/``from``/``to``/``by``, ``keyTimes``,
    every ``calcMode`` (``discrete``, ``linear``, ``paced`` with distances
    between numbers or colors, ``spline`` with ``keySplines``), ``keyPoints``
    and ``additive="sum"``. Videos show their frame at *time*. ``begin`` and ``end`` lists may hold sync bases
    (``other.end + 1s``) and event bases (``button.click``), which start at the matching *events*: each is
    ``(element, id or page point, event, seconds)``; a point goes to the topmost element there that takes
    pointer events, and a ``mouseout`` at a point is the pointer leaving the page there. An event reaches its element, the ancestors and what a ``<use>`` shows. An
    element under the pointer (a ``mouseover`` not yet followed by a ``mouseout``) takes its hover style.
    ``indefinite`` and events that do not happen never occur, so animations waiting only on them stay idle.

    The frame keeps the page and the layout of the drawing at rest, as a browser playing the file does: an
    auto-sized document is sized to its content before anything moves, and layout groups become plain groups,
    so a pulsing or bouncing child neither re-lays out its stack nor resizes the page.
    """
    from ...document import Document
    from ...model.elements.animation import AnimationElement
    from ...model.elements.core import refresh_shared
    from ...model.layout import settle
    from .._render._rendering import fixed_layouts

    refresh_shared(document.root)
    root = document.root.clone()
    if Document(root=root, theme=document.theme).auto_size:
        Document(root=root, theme=document.theme).fit_to_content()
    settle(root)
    fixed_layouts(root)
    # A moment is frozen: its copies of shared definitions keep their animated values instead of
    # being rewritten from the (unanimated) originals before output.
    vars(root).pop("_foreign_definitions", None)
    vars(root)["_source_path"] = document.root.__dict__.get("_source_path")
    copy = Document(root=root, theme=document.theme)
    fired = _fired(events, document.root, root)
    animations = list(root.find_all(AnimationElement))
    motions: dict[int, tuple[Element, Matrix]] = {}
    for animation in animations:
        target = _target(animation, root)
        interval = timing(animation, time, events=fired)
        progress = interval.progress(time)
        if target is not None and progress is not None:
            _apply(animation, target, progress, motions, iteration(interval, time))
    for target, motion in motions.values():
        target.matrix = motion @ target.matrix  # type: ignore[attr-defined]
    if fired:
        _hover(root, fired, time)
    for animation in animations:
        if animation.parent is not None:
            animation.parent.remove(animation)
    from ._space import play_tracks

    play_tracks(root, time)
    for node in root.iter():
        play = getattr(type(node), PLAY_HOOK, None)
        if play is not None:
            play(node, time)
    return copy


def state_at(target: Element, animations: Iterable[Element], time: float) -> tuple[dict[str, str], Matrix | None]:
    """What *animations* (all of *target*, in document order) make *target* at *time*: attribute values and transform.

    The values are those of each attribute an ``<animate>``, ``<set>`` or ``<animateColor>`` changes; the matrix is
    the whole transform (the element's own, the ``<animateTransform>`` values and any ``<animateMotion>``), or None
    when no animation moves *target*. *target* is left as it was.
    """
    animations = list(animations)
    names = {str(animation.get("attributeName", "")) for animation in animations
             if animation.tag not in ("animateTransform", "animateMotion")}
    moves = any(animation.tag in ("animateTransform", "animateMotion") for animation in animations)
    kept = {name: target.get(name) for name in (*names, "transform")}
    motions: dict[int, tuple[Element, Matrix]] = {}
    for animation in animations:
        interval = timing(animation, time)
        progress = interval.progress(time)
        if progress is not None:
            _apply(animation, target, progress, motions, iteration(interval, time))
    values = {name: str(target.get(name)) for name in sorted(names) if target.get(name) is not None}
    matrix = target.matrix if moves else None  # type: ignore[attr-defined]
    if matrix is not None and id(target) in motions:
        matrix = motions[id(target)][1] @ matrix
    for name, value in kept.items():
        target.set(name, value)
    return values, matrix


def is_timed(document: Document) -> bool:
    """Whether *document* changes over time: it holds SMIL animation or something that plays, such as a video."""
    from ...model.elements.animation import AnimationElement
    from .._constants import MOTION_3D

    return document.root.find(AnimationElement) is not None or any(
        hasattr(type(node), PLAY_HOOK) or MOTION_3D in node.__dict__ for node in document.root.iter())
