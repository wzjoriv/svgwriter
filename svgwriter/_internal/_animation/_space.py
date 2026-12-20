"""
3D transform animations of flat elements: tracks kept on the element, sampled into SMIL on output.

SMIL can only animate 2D transforms, so ``el.animate.rotate_y(180)`` keeps a :class:`Track3D` on
the element (the 3D intent) and is played two ways: :func:`play_tracks` applies the tracks at one
moment (``Document.snapshot``, video, animated rasters), and :func:`sampled_animations` writes them as
SMIL sampled at 30 per second: an
affine motion as additive ``animateTransform`` steps on the element, a perspective one as ``d``
values of its projected outlines (and frames for images).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .._constants import BACKFACE, MATRIX_3D, MOTION_3D
from .._numbers import clamp01

if TYPE_CHECKING:
    from ...model.elements.core import Element
    from ...model.transform.matrix import Matrix
    from ...model.transform.matrix3d import Matrix3D

__all__ = ["Track3D", "add_track", "play_tracks", "projected_frames", "sampled_animations",
           "sampled_states", "state_at"]



@dataclass(frozen=True)
class Track3D:
    """One 3D animation: an operation growing from nothing to its full amount over a time span.

    Parameters
    ----------
    kind : {"rotate3d", "translate3d", "perspective"}
        The operation.
    amount : tuple of float
        ``(x, y, z, degrees)``, ``(dx, dy, dz)`` or ``(distance,)``.
    pivot : (float, float)
        Fixed point in the element's own coordinates.
    begin, dur : float
        Start and length in seconds.
    ease : Ease
        Timing curve.
    freeze : bool
        Hold the end state.
    repeat : float
        Number of plays (``math.inf`` forever).

    Examples
    --------
    >>> from svgwriter.model.elements.animation import Ease
    >>> from svgwriter._internal._animation._space import Track3D
    >>> turn = Track3D("rotate3d", (0, 1, 0, 60), (0.0, 0.0), 0.0, 1.0, Ease("linear"), True, 1.0)
    >>> turn.matrix_at(1.0).map(10, 0)
    Point(x=5.0, y=0.0)
    """

    kind: str
    amount: tuple[float, ...]
    pivot: tuple[float, float]
    begin: float
    dur: float
    ease: Any
    freeze: bool
    repeat: float

    @property
    def end(self) -> float:
        """When the last play finishes (``math.inf`` for ever)."""
        return self.begin + self.dur * self.repeat

    def matrix_at(self, progress: float) -> Matrix3D:
        """The operation at *progress* (0 to 1), about the pivot."""
        from ...model.transform.matrix3d import Matrix3D

        if self.kind == "rotate3d":
            x, y, z, degrees = self.amount
            op = Matrix3D.rotate3d(x, y, z, degrees * progress)
        elif self.kind == "translate3d":
            op = Matrix3D.translate(*(v * progress for v in self.amount))
        else:
            op = Matrix3D((1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0,
                           0.0, 0.0, -progress / self.amount[0], 1.0))
        px, py = self.pivot
        return Matrix3D.translate(px, py) @ op @ Matrix3D.translate(-px, -py)

    def progress(self, time: float) -> float | None:
        """The eased progress at *time* seconds, or None when the track adds nothing then."""
        if time < self.begin or self.dur <= 0:
            return None if time < self.begin else (1.0 if self.freeze else None)
        if time >= self.end:
            return 1.0 if self.freeze else None
        cycle = (time - self.begin) / self.dur
        return float(self.ease(cycle - math.floor(cycle)))


def _timing(track: Track3D) -> tuple[float, float, float]:
    return track.begin, track.dur, track.repeat


def add_track(element: Element, track: Track3D) -> None:
    """Keep *track* on *element*, after its other 3D tracks.

    Raises
    ------
    ValueError
        If a track that repeats for ever would play next to one with other timing (one sampled
        SMIL timeline cannot hold both).
    """
    tracks: list[Track3D] = element.__dict__.setdefault(MOTION_3D, [])
    if any(math.isinf(t.repeat) for t in [*tracks, track]) and any(_timing(t) != _timing(track) for t in tracks):
        raise ValueError("a 3D animation that repeats for ever needs the same begin, dur and repeat as the "
                         "element's other 3D animations")
    tracks.append(track)


def state_at(base: Matrix3D, tracks: list[Track3D], time: float) -> Matrix3D:
    """*base* followed (in the element's own frame) by every track at *time*."""
    state = base
    for track in tracks:
        progress = track.progress(time)
        if progress is not None:
            state = state @ track.matrix_at(progress)
    return state


def play_tracks(root: Element, time: float) -> None:
    """Apply the 3D tracks in *root* at *time* seconds and drop them, as for the SMIL of one moment."""
    for node in root.iter():
        tracks = node.__dict__.pop(MOTION_3D, None)
        if tracks:
            node.matrix3d = state_at(node.matrix3d, tracks, time)  # type: ignore[attr-defined]


def _schedule(tracks: list[Track3D]) -> tuple[list[float], float, float, dict[str, str]]:
    """Sample times, the begin and span of the written animation, and its repeat/fill attributes."""
    from .._constants import PROJECTION_RATE

    first = tracks[0]
    if all(_timing(t) == _timing(first) for t in tracks):
        begin, span = first.begin, first.dur
        times = [begin + span * i / max(1, math.ceil(span * PROJECTION_RATE))
                 for i in range(max(1, math.ceil(span * PROJECTION_RATE)) + 1)]
        times[-1] = begin + span * (1 - 1e-9)
        extra = {"fill": "freeze" if first.freeze else "remove"}
        if first.repeat != 1:
            extra["repeatCount"] = "indefinite" if math.isinf(first.repeat) else f"{first.repeat:g}"
        return times, begin, span, extra
    begin = min(t.begin for t in tracks)
    end = max(t.end for t in tracks)
    span = end - begin
    count = max(1, math.ceil(span * PROJECTION_RATE))
    marks = {begin + span * i / count for i in range(count + 1)}
    for track in tracks:
        marks.update(track.begin + track.dur * k for k in range(int(track.repeat) + 1))
    times = sorted(t for t in marks if begin <= t <= end)
    return times, begin, span, {"fill": "freeze"}


def _key_times(times: list[float], begin: float, span: float) -> str:
    keys = [0.0 if span <= 0 else clamp01((t - begin) / span) for t in times]
    keys[0], keys[-1] = 0.0, 1.0
    return ";".join(f"{k:.6g}" for k in keys)


def _decomposed(matrices: list[Matrix]) -> list[tuple[float, ...]]:
    """``(tx, ty, angle, skew, sx, sy)`` per matrix, kept continuous from one to the next."""
    rows: list[tuple[float, ...]] = []
    for matrix in matrices:
        tx, ty, angle, skew, sx, sy = matrix.decompose()
        if rows:
            last = rows[-1][2]
            options = []
            for a, x, y in ((angle, sx, sy), (angle + 180.0, -sx, -sy)):
                a = a + 360.0 * round((last - a) / 360.0)
                options.append((abs(a - last), a, x, y))
            _, angle, sx, sy = min(options)
        rows.append((tx, ty, angle, skew, sx, sy))
    return rows


def _animation(tag: str, attributes: dict[str, str]) -> Element:
    from ...model.elements.core import Element

    made = Element.lookup(tag)
    assert made is not None
    element = made.__new__(made)
    Element.__init__(element)
    element.attributes.update(attributes)
    return element


def sampled_animations(element: Element) -> list[Element]:
    """Additive ``animateTransform`` children that play *element*'s 3D tracks when none of them has perspective.

    Parameters
    ----------
    element : Element
        An element with 3D tracks.

    Returns
    -------
    list of Element
        One animation per transform part that moves (translate, rotate, skewX, scale), plus a ``visibility``
        animation when a hidden backface turns towards the viewer.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._animation._space import sampled_animations
    >>> card = svg.rect(0, 0, 10, 10)
    >>> _ = card.animate.rotate_y(180, duration=1)
    >>> [a.get("type") for a in sampled_animations(card)]
    ['translate', 'scale']
    """
    states, timing = _states(element)
    rest = element.matrix.inverse()  # type: ignore[attr-defined]
    rows = _decomposed([rest @ state.to_matrix() for state in states])
    made = []
    for kind, columns, rest_value in (("translate", (0, 1), 0.0), ("rotate", (2,), 0.0), ("skewX", (3,), 0.0),
                                      ("scale", (4, 5), 1.0)):
        if all(abs(row[c] - rest_value) < 1e-9 for row in rows for c in columns):
            continue
        values = ";".join(" ".join(_number(row[c]) for c in columns) for row in rows)
        made.append(_animation("animateTransform", {"attributeName": "transform", "type": kind, "values": values,
                                                    "additive": "sum", **timing}))
    return made + _visibility([element], states, element, timing)


def _number(value: float) -> str:
    return "0" if abs(value) < 1e-9 else f"{value:.6g}"


def sampled_states(element: Element) -> list[Matrix3D]:
    """The element's 3D transform at each sample of its tracks (see :func:`sampled_animations`)."""
    return _states(element)[0]


def _states(element: Element) -> tuple[list[Matrix3D], dict[str, str]]:
    tracks: list[Track3D] = element.__dict__[MOTION_3D]
    base = element.matrix3d  # type: ignore[attr-defined]
    times, begin, span, extra = _schedule(tracks)
    timing = {"begin": f"{begin:g}s", "dur": f"{span:g}s", "keyTimes": _key_times(times, begin, span), **extra}
    return [state_at(base, tracks, t) for t in times], timing


class _Holding:
    """Give *element* each sampled 3D transform in turn (``with`` restores its own)."""

    def __init__(self, element: Element) -> None:
        self.element, self.key = element, MATRIX_3D
        self.saved = element.__dict__.get(MATRIX_3D)

    def __enter__(self) -> _Holding:
        return self

    def hold(self, state: Matrix3D) -> None:
        self.element.__dict__[self.key] = state

    def __exit__(self, *exc: object) -> None:
        if self.saved is None:
            self.element.__dict__.pop(self.key, None)
        else:
            self.element.__dict__[self.key] = self.saved


def _visibility(nodes: list[Element], states: list[Matrix3D], element: Element,
                timing: dict[str, str]) -> list[Element]:
    """A discrete ``visibility`` animation: hidden while any of *nodes* hides a backface facing the viewer."""
    from .._space3d import faces_away

    nodes = [node for node in nodes if BACKFACE in node.__dict__]
    if not nodes:
        return []
    seen = []
    with _Holding(element) as holding:
        for state in states:
            holding.hold(state)
            seen.append("hidden" if any(faces_away(node) for node in nodes) else "visible")
    if set(seen) == {"visible"}:
        return []
    return [_animation("animate", {"attributeName": "visibility", "values": ";".join(seen), "calcMode": "discrete",
                                   **timing})]


def projected_frames(element: Element) -> Element | None:
    """*element* projected at rest, its leaves animated through the sampled 3D tracks.

    Paths animate ``d`` (every frame shares one command structure), images their box and
    picture (discretely), and leaves under a hidden backface their ``visibility``.

    Parameters
    ----------
    element : Element
        An element with 3D tracks that reach perspective.

    Returns
    -------
    Element or None
        The animated stand-in, or None when nothing is drawn.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._animation._space import projected_frames
    >>> card = svg.rect(0, 0, 10, 10).perspective(50)
    >>> _ = card.animate.rotate_y(60, duration=1)
    >>> projected_frames(card).children[0].get("attributeName")
    'd'
    """
    from .._render._perspective import bake
    from .._space3d import faces_away

    states, timing = _states(element)
    splits: dict[int, list[int]] = {}
    bake(element, keep_id=False, record=splits, backfaces=False)
    with _Holding(element) as holding:
        for state in states:
            holding.hold(state)
            bake(element, keep_id=False, record=splits, backfaces=False)
        frames = []
        for state in states:
            holding.hold(state)
            pairs: list[tuple[Element, Element]] = []
            bake(element, keep_id=False, splits=splits, backfaces=False, pairs=pairs)
            frames.append(pairs)
    rest_pairs: list[tuple[Element, Element]] = []
    rest = bake(element, keep_id=False, splits=splits, backfaces=False, pairs=rest_pairs)
    for index, (source, leaf) in enumerate(rest_pairs):
        sampled = [frame[index][1] for frame in frames if index < len(frame)]
        if len(sampled) != len(states):
            continue
        if leaf.tag == "path":
            values = [str(s.get("d")) for s in sampled]
            if len(set(values)) > 1:
                leaf.add(_animation("animate", {"attributeName": "d", "values": ";".join(values), **timing}))
        else:
            for name in ("x", "y", "width", "height", "xlink:href"):
                values = [str(s.get(name)) for s in sampled]
                if len(set(values)) > 1:
                    leaf.append(_animation("animate", {"attributeName": name, "values": ";".join(values),
                                                       "calcMode": "discrete", **timing}))
        owners = [node for node in element.iter() if BACKFACE in node.__dict__ and _inside(source, node)]
        if any(faces_away(node) for node in owners):
            leaf.attributes["visibility"] = "hidden"
        for made in _visibility(owners, states, element, timing):
            leaf.add(made)
    return rest


def _inside(node: Element | None, ancestor: Element) -> bool:
    while node is not None:
        if node is ancestor:
            return True
        node = node.parent
    return False
