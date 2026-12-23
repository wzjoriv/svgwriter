"""
The scrub interaction: a knob dragged along a track sets the document clock.

The knob carries its settings as ``data-scrub-*`` attributes and travels along the track with the clock (an
ordinary ``<animateTransform>``), so playing the file moves it. Pages add a fixed script that reads the attributes
and seeks the clock; the plain SVG gets a script-free stand-in built from event-started SMIL: the track is split into
one segment per stop, and each stop has ``<set>`` elements holding every animated value it shows.
"""

from __future__ import annotations

from typing import Literal

from ..._internal._animation._smil import state_at
from ..._internal._animation._timing import clock
from ..._internal._constants import (
    SCRUB_AXIS,
    SCRUB_BEGIN,
    SCRUB_DURATION,
    SCRUB_LOOP,
    SCRUB_REST,
    SCRUB_STEPS,
    SCRUB_STOP,
    SCRUB_TRACK,
)
from ..._internal._numbers import format_number
from ..._internal._tree import ancestors
from ...model.elements.animation import AnimateTransform, AnimationElement, Set
from ...model.elements.core import Element
from ...model.elements.shapes import Rect
from ...model.elements.structure import Group
from ...model.layout import Layout, settle
from ...model.pathdata import BBox
from ...model.transform.matrix import Matrix
from ._constants import SCRUB_CLICK_DELAY, SCRUB_SAMPLE_GAP, SCRUB_STOPS

__all__ = ["add_scrub"]

Axis = Literal["x", "y"]
Part = Literal["translate", "rotate", "skewX", "scale"]


def _seconds(value: float) -> str:
    return f"{format_number(value)}s"


def _animated(animation: Element) -> Element | None:
    """The element *animation* changes: the one its ``href`` names, else its parent."""
    href = animation.get("href") or animation.get("xlink:href")
    if href:
        return animation.root.get_element_by_id(str(href).lstrip("#"))
    return animation.parent


def _page_box(element: Element) -> BBox:
    """*element*'s box in page coordinates (the user space of the outermost ``<svg>``)."""
    box = element.local_bbox
    if box is None:
        raise ValueError(f"the scrub {element.tag} has nothing to measure; give it a size")
    matrix = element.page_matrix  # type: ignore[attr-defined]
    corners = [matrix.map(x, y) for x in (box.left, box.right) for y in (box.top, box.bottom)]
    return BBox.from_points(corners)


def _clocked(root: Element, scope: Element) -> list[Element]:
    """The animations under *root* that change something in *scope* and start on a plain clock value."""
    found = []
    for animation in root.find_all(AnimationElement):
        if SCRUB_STOP in animation.attributes or clock(animation.get("begin", "0s")) is None:
            continue
        changed = _animated(animation)
        if changed is not None and (changed is scope or any(node is scope for node in ancestors(changed))):
            found.append(animation)
    return found


def _span(animations: list[Element], begin: float) -> float:
    """Seconds from *begin* to the end of the last of *animations* (each ``begin + dur``)."""
    ends = []
    for animation in animations:
        dur = clock(animation.get("dur", "indefinite"))
        if dur is not None:
            ends.append((clock(animation.get("begin", "0s")) or 0.0) + dur)
    if not ends:
        raise ValueError("nothing in the scrub's scope is animated on the document clock; pass duration=")
    return max(ends) - begin


def _transforms(matrix: Matrix) -> list[tuple[Part, str]]:
    """``animateTransform`` parts (type, value) that together give *matrix*, the first replacing the rest."""
    parts = matrix.decompose()
    found: list[tuple[Part, str]] = [("translate", f"{format_number(parts.tx)} {format_number(parts.ty)}")]
    if abs(parts.angle) > SCRUB_SAMPLE_GAP:
        found.append(("rotate", format_number(parts.angle)))
    if abs(parts.skew_x) > SCRUB_SAMPLE_GAP:
        found.append(("skewX", format_number(parts.skew_x)))
    if abs(parts.sx - 1) > SCRUB_SAMPLE_GAP or abs(parts.sy - 1) > SCRUB_SAMPLE_GAP:
        found.append(("scale", f"{format_number(parts.sx)} {format_number(parts.sy)}"))
    return found


def _hold(target: Element, values: dict[str, str], matrix: Matrix | None, begin: str, end: str, stop: int) -> None:
    """Hold *target* at one stop's sampled *values* and *matrix* from *begin* until *end*."""
    marks = {SCRUB_STOP: str(stop)}
    for name, value in values.items():
        target.add(Set(attribute_name=name, to=value, begin=begin, end=end, attributes=marks))
    if matrix is None:
        return
    for index, (kind, value) in enumerate(_transforms(matrix)):
        target.add(AnimateTransform(attribute_name="transform", type=kind, values=value, begin=begin, end=end,
                                    additive="sum" if index else "replace", attributes=marks))


def _stand_in(root: Element, knob: Element, groups: list[tuple[Element, list[Element]]], *, axis: Axis, track_box: BBox,
              knob_box: BBox, shifts: list[float], times: list[float]) -> None:
    """The script-free scrub: track segments jump to their stop, a click on the knob steps to the next one.

    Ids join with "_", since SMIL event timing breaks on ids with "-" in browsers. Held values end on a press
    anywhere in the stand-in (it bubbles to its group), so the knob plays while pressed; browsers do not start
    sync bases (``other.begin``) on event-begun intervals, so every timing names its events. A stop starts just
    after its click, so the press of that click (which ends the stop before) never ends it too.
    """
    name = knob.ensure_id().replace("-", "_")
    count = len(times)
    segments = [f"{name}_stop{index}" for index in range(count)]
    nexts = [f"{name}_next{index}" for index in range(count)]
    late = f"+{_seconds(SCRUB_CLICK_DELAY)}"
    starts = [f"{segments[index]}.click{late}; {nexts[index - 1]}.click{late}" for index in range(count)]
    layer = Group(id=f"{name}_stops", attributes={SCRUB_STOP: "all"})
    low, high = (track_box.left, track_box.right) if axis == "x" else (track_box.top, track_box.bottom)
    across = track_box.union(knob_box)
    stops = [low + (high - low) * index / (count - 1) for index in range(count)]
    for index, stop in enumerate(stops):
        start = low if index == 0 else (stop + stops[index - 1]) / 2
        end = high if index == count - 1 else (stop + stops[index + 1]) / 2
        if axis == "x":
            box = (start, across.top, end - start, across.height)
        else:
            box = (across.left, start, across.width, end - start)
        layer.add(Rect(*box, id=segments[index], fill="#000", fill_opacity=0))
    for index, shift in enumerate(shifts):
        dx, dy = (shift, 0.0) if axis == "x" else (0.0, shift)
        target = layer.add(Rect(knob_box.left + dx, knob_box.top + dy, knob_box.width, knob_box.height,
                                id=nexts[index], fill="#000", fill_opacity=0, visibility="hidden"))
        others = "; ".join(starts[other] for other in range(count) if other != index)
        target.add(Set(attribute_name="visibility", to="visible", begin=starts[index], end=others,
                       attributes={SCRUB_STOP: str(index)}))
    for index, moment in enumerate(times):
        for target, animations in groups:
            values, matrix = state_at(target, animations, moment)
            _hold(target, values, matrix, starts[index], f"{name}_stops.mousedown", index)
    root.add(layer)


def add_scrub(knob: Element, track: Element, *, axis: Axis, target: Element | None, begin: float,
              duration: float | None, steps: int | None, rest: float | None) -> None:
    """Make *knob* a scrub along *track*; see :func:`svgwriter.library.interactions.scrub` for the options."""
    if axis not in ("x", "y"):
        raise ValueError(f"axis is 'x' or 'y', got {axis!r}")
    if not isinstance(track, Element):
        raise TypeError(f"track is the element the knob slides along, got {type(track).__name__}")
    if track is knob:
        raise ValueError("the track is the element the knob slides along, not the knob itself")
    if steps is not None and (isinstance(steps, bool) or not isinstance(steps, int) or steps < 2):
        raise ValueError(f"steps is a whole number of stops, 2 or more (both ends count), got {steps!r}")
    if SCRUB_TRACK in knob.attributes:
        raise ValueError("the knob is a scrub already")
    root = knob.root
    if root is knob or track.root is not root:
        raise ValueError("put the knob and the track in one drawing before making the scrub")
    scope = root if target is None else target
    if target is not None and target.root is not root:
        raise ValueError("the scrub's target must be in the same drawing as the knob")
    animations = _clocked(root, scope)
    duration = _span(animations, begin) if duration is None else float(duration)
    if not duration > 0:
        raise ValueError(f"the scrub covers a positive number of seconds, got duration={duration!r}")
    resting = begin if rest is None else float(rest)
    if not begin <= resting <= begin + duration:
        raise ValueError(f"rest={rest!r} is outside the track's {format_number(begin)}s to "
                         f"{format_number(begin + duration)}s")
    loop = any(str(animation.get("repeatCount", "")) == "indefinite" for animation in animations)
    settle(root)
    track_box, knob_box = _page_box(track), _page_box(knob)
    low, high = (track_box.left, track_box.right) if axis == "x" else (track_box.top, track_box.bottom)
    if high - low <= 0:
        raise ValueError(f"the track has no length along {axis}")
    center = knob_box.center.x if axis == "x" else knob_box.center.y
    resting_share = (resting - begin) / duration
    linear = knob.page_matrix  # type: ignore[attr-defined]
    inverse = Matrix(linear.a, linear.b, linear.c, linear.d, 0, 0).inverse()

    def local(page_shift: float) -> tuple[float, float]:
        point = inverse.map(page_shift, 0) if axis == "x" else inverse.map(0, page_shift)
        return point.x, point.y

    def shift(share: float) -> float:
        return low + (high - low) * share - center

    if abs(shift(resting_share)) > SCRUB_SAMPLE_GAP:
        if isinstance(knob.parent, Layout):
            raise ValueError(f"the knob is placed by its {type(knob.parent).__name__}, so it cannot move to rest "
                             "on the track; put the knob and the track in a plain group, or place the knob at rest")
        knob.matrix = knob.matrix @ Matrix.translate(*local(shift(resting_share)))  # type: ignore[attr-defined]
    knob_box = _page_box(knob)
    travel = [local(shift(share) - shift(resting_share)) for share in (0.0, 1.0)]
    motion = AnimateTransform(attribute_name="transform", type="translate", additive="sum",
                              values=";".join(f"{format_number(x)} {format_number(y)}" for x, y in travel),
                              begin=_seconds(begin), dur=_seconds(duration), fill="freeze",
                              repeat_count="indefinite" if loop else None)
    knob.add(motion)
    settings = {SCRUB_TRACK: f"#{track.ensure_id()}", SCRUB_AXIS: axis, SCRUB_BEGIN: format_number(begin),
                SCRUB_DURATION: format_number(duration)}
    if steps is not None:
        settings[SCRUB_STEPS] = str(steps)
    if rest is not None:
        settings[SCRUB_REST] = format_number(resting)
    if loop:
        settings[SCRUB_LOOP] = ""
    for key, value in settings.items():
        knob.set(key, value)
    count = steps or SCRUB_STOPS
    shares = [index / (count - 1) for index in range(count)]
    last = begin + duration - (SCRUB_SAMPLE_GAP if loop else 0.0)
    times = [min(begin + duration * share, last) for share in shares]
    groups: dict[int, tuple[Element, list[Element]]] = {}
    for animation in [*animations, motion]:
        changed = _animated(animation)
        if changed is not None:
            groups.setdefault(id(changed), (changed, []))[1].append(animation)
    _stand_in(root, knob, list(groups.values()), axis=axis, track_box=track_box, knob_box=knob_box,
              shifts=[shift(share) - shift(resting_share) for share in shares], times=times)
