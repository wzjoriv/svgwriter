"""
Rendering a document over time: renderers, animation length and frames.
"""

from __future__ import annotations

import importlib
import math
from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING, Final

from ..._internal._constants import DEFAULT_FPS
from ..._internal._registry import Catalogue, Registry
from ._constants import TIME_SCALE, TIMECOUNT_RE
from ._frames import Frame, frame_times, to_frame

if TYPE_CHECKING:
    from ...document import Document
    from ...types import FrameData, Renderer, Update

__all__ = [
    "DEFAULT_FPS",
    "RENDERERS",
    "renderers",
    "animation_duration",
    "frames",
]



RENDERERS: Final[Registry[Callable[[Document, float], FrameData]]] = Registry("renderer")
"""The renderer registry, ``svg.registry.renderer``: ``@svg.registry.renderer(name=)`` adds one.

Examples
--------
>>> import svgwriter as svg
>>> @svg.registry.renderer(name="myraster")
... def render(document, seconds):
...     return document.rasterize()
>>> svg.renderers.get("myraster") is render
True
>>> _ = svg.registry.renderer.unregister("myraster")
"""
renderers: Final[Catalogue[Callable[[Document, float], FrameData]]] = Catalogue(RENDERERS)
"""Renderers by name, chosen with ``renderer="name"``: ``list()``, ``get(name)``."""


def _raster(document: Document, seconds: float) -> FrameData:
    from ...ops._render import render_frame

    return render_frame(document, seconds)


RENDERERS._add_builtin("raster", _raster)
RENDERERS.renamed.update(skia="raster")


def _resolve_renderer(renderer: Renderer | str | None) -> Renderer:
    """Return a renderer from a callable, a registered name or ``"module:function"``.

    Parameters
    ----------
    renderer : callable, str or None
        A renderer, the name of a registered one, or a ``"module:function"``
        import path.

    Returns
    -------
    callable
        ``renderer(document, seconds)`` returning PNG bytes or an RGBA array.

    Raises
    ------
    ValueError
        If `renderer` is None.
    UnknownNameError
        If `renderer` is an unregistered name without a colon; the message suggests the closest names.
    TypeError
        If a ``"module:function"`` path names something that is not callable.

    See Also
    --------
    svgwriter.registry.renderer : Register a named renderer.

    Examples
    --------
    >>> from svgwriter.motion.video._animation import _resolve_renderer
    >>> callable(_resolve_renderer("raster"))
    True
    >>> _resolve_renderer("nope")
    Traceback (most recent call last):
    ...
    svgwriter.errors.UnknownNameError: unknown renderer 'nope'; it is one of 'raster' (svg.registry.renderer adds one)
    """
    if callable(renderer):
        return renderer
    if renderer is None:
        names = ", ".join(renderers.list())
        raise ValueError(
            "no renderer given; pass renderer=callable(document, seconds) returning PNG bytes or an RGBA array, "
            f"a registered name ({names}) or 'module:function'"
        )
    module_name, sep, attribute = renderer.partition(":")
    if not sep:
        found = renderers.find(renderer)
        if found is None:
            raise RENDERERS._missing(renderer)
        return found
    found = getattr(importlib.import_module(module_name), attribute)
    if not callable(found):
        raise TypeError(f"{renderer!r} is not callable")
    return found  # type: ignore[no-any-return]


def _seconds(value: object) -> float | None:
    match = TIMECOUNT_RE.match(str(value))
    if match is None:
        return None
    return float(match.group(1)) * TIME_SCALE[match.group(2)]


def animation_duration(document: Document) -> float | None:
    """End of the last SMIL animation (``begin + dur``) or playing video in seconds.

    Only plain clock values count; event or syncbase timings are ignored. A video counts when it plays
    without looping, until its footage runs out.

    Parameters
    ----------
    document : Document
        The drawing to inspect.

    Returns
    -------
    float or None
        The end time in seconds, or None when no animation qualifies.

    See Also
    --------
    frames : Uses this as the default duration.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.motion.video import animation_duration
    >>> doc = svg.Document(10, 10)
    >>> animation_duration(doc) is None
    True
    """
    from ..._internal._constants import MOTION_3D
    from ...model.elements.animation import AnimationElement
    from ._element import Video

    ends = []
    for element in document.root.find_all(AnimationElement):
        dur = _seconds(element.get("dur", ""))
        if dur is not None:
            ends.append((_seconds(element.get("begin", 0)) or 0.0) + dur)
    for node in document.root.iter():
        for track in node.__dict__.get(MOTION_3D, ()):
            if math.isfinite(track.end):
                ends.append(track.end)
    for video in document.root.find_all(Video):
        end = video._ends_at()
        if end is not None:
            ends.append(end)
    return max(ends) if ends else None


def frames(
    document: Document,
    *,
    fps: float = DEFAULT_FPS,
    duration: float | None = None,
    renderer: Renderer | str | None = None,
    update: Update | None = None,
) -> Iterator[Frame]:
    """Render one frame per ``1/fps`` seconds without encoding them.

    Frames are produced lazily, so the document can be changed by `update`
    between them.

    Parameters
    ----------
    document : Document
        The drawing.
    fps : float, optional
        Frames per second. Defaults to 30.0.
    duration : float, optional
        Seconds to render. Defaults to the end of the document's SMIL animations.
    renderer : callable, str or None, optional
        ``renderer(document, seconds)``, a registered name such as ``"raster"`` or
        ``"module:function"``. Defaults to None, which raises; there is no
        default renderer.
    update : callable, optional
        ``update(document, seconds)`` called before each frame. Defaults to None.

    Yields
    ------
    Frame
        The checked frame for each sample time.

    Raises
    ------
    ValueError
        If no renderer is given, or no duration is given and the document has no
        plain-clock SMIL animation.

    See Also
    --------
    svgwriter.Document.to_video : Encode the frames into a video.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.motion.video import frames
    >>> doc = svg.Document(8, 6)
    >>> [(f.index, f.width, f.height) for f in frames(doc, fps=2, duration=1, renderer="raster")]
    [(0, 8, 6), (1, 8, 6)]
    """
    draw = _resolve_renderer(renderer)
    length = duration if duration is not None else animation_duration(document)
    if length is None:
        raise ValueError("pass duration=...; the document has no SMIL animation with a plain 'dur'")
    for index, seconds in enumerate(frame_times(fps, length)):
        if update is not None:
            update(document, seconds)
        yield to_frame(index, seconds, draw(document, seconds))
