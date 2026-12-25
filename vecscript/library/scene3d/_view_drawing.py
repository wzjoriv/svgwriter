"""
How a :class:`~vecscript.scene3d.View3D` draws: the renderer it picks, what it draws from (to tell when to draw
again), its camera settled into the world's unit, and painting again under a document's theme.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

import numpy as np

from ...model.elements import Group, Path

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...model.elements import Rect
    from ...model.elements.core import Element
    from ...types import EdgeLines, HiddenEdges
    from .camera import Camera
    from .renderers import RenderJob, RenderResult
    from .view import View3D
    from .world import Node

__all__ = ["automatic", "drawn_state", "edge_group", "redraw_themed", "renderer_named", "rerender", "restyled_edges",
           "settle_camera", "with_edges"]


def settle_camera(camera: Camera, world: Node) -> None:
    """Settle the lengths of a camera outside any world into the unit of the world the view draws.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> camera = scene3d.OrthographicCamera(height="2cm")
    >>> settle_camera(camera, scene3d.World(unit="mm"))
    >>> camera.height
    20.0
    """
    from ._kept import settle

    if camera._space() is None:
        unit = world._space()
        if unit is not None:
            settle(camera, unit)


def renderer_named(name: str | None) -> Callable[[RenderJob], RenderResult]:
    """The registered 3D renderer called *name* (the vector one for None); unknown names raise with the closest ones.

    Examples
    --------
    >>> renderer_named(None) is renderer_named("vector")
    True
    """
    from ..._internal._presets import RENDERERS3D

    if name is not None and not isinstance(name, str):
        raise TypeError(f"renderer is a registered renderer name, got {name!r}")
    return RENDERERS3D.get("vector" if name is None else name)


def automatic(world: Node, limit: int, *, warn: bool = True) -> str:
    """``"vector"`` for a world of at most *limit* faces, else ``"raster"``, warning (with *warn*) that the view switched.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> automatic(scene3d.box(), 100), automatic(scene3d.box(), 4, warn=False)
    ('vector', 'raster')
    """
    import warnings

    from ..._internal._errors import ExportLossWarning
    from ..._internal._losses import outside_stacklevel
    from .render.project import face_count

    faces = face_count(world)
    if faces <= limit:
        return "vector"
    if not warn:
        return "raster"
    warnings.warn(f"View3D: {faces:,} faces, drawn as raster; pass renderer=\"vector\" to keep paths",
                  ExportLossWarning, stacklevel=outside_stacklevel())
    return "raster"


def drawn_state(view: View3D) -> tuple[Any, ...]:
    """What *view* draws from now: its world, and its camera with the nodes the camera hangs from.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> view = scene3d.View3D(scene3d.box(), scene3d.PerspectiveCamera().orbit(distance=5))
    >>> before = drawn_state(view)
    >>> _ = view.camera.orbit(distance=6)
    >>> drawn_state(view) == before
    False
    """
    from ._changes import state, version

    camera = view.camera
    holders = []
    node = camera.parent
    while node is not None:
        holders.append(node)
        node = node.parent
    return (state(view.world, camera), tuple((id(holder), version(holder)) for holder in holders))


def redraw_themed(token: object, redraw: Callable[[Element], None], view: Element) -> None:
    """Paint *view* again under the theme in effect: with *redraw* when it is the drawing that made it, else (a copy)
    by drawing the copy's own world again. A drawing edited by hand is kept as it is, as components keep theirs."""
    from ..._internal._parts import edited, remember_repaint

    if edited(view):
        return
    if view.__dict__.get("_drawn_by") is token:
        redraw(view)
    else:
        cast("View3D", view)._draw(remember=False)
    remember_repaint(view)


def rerender(render: Callable[[RenderJob], RenderResult], job: RenderJob, backdrop: Rect | None, view: Element) -> None:
    """Draw *view* again with *render* under the theme in effect, over its *backdrop* (the background rectangle)."""
    from ...model.elements.core import Element

    drawn = render(job)
    kept = [backdrop] if backdrop is not None else []
    for child in view.children:
        if isinstance(child, Element):
            child.parent = None
    view.children = []
    for child in [*kept, *drawn.children]:
        view.add(child)
    vars(view)["_shadow"] = drawn.shadow


def restyled_edges(view: Element) -> dict[str, Any]:
    """The attributes *view*'s edge lines were given since they were drawn, to give the lines drawn next.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> world = scene3d.World()
    >>> crate = world.add(scene3d.box())
    >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=4)
    >>> view = scene3d.View3D(world, camera, edges="crease")
    >>> view.edges.stroke = "navy"
    >>> restyled_edges(view)
    {'stroke': 'navy'}
    """
    lines = view.__dict__.get("_edges")
    if lines is None:
        return {}
    drawn = view.__dict__.get("_edge_look", {})
    return {key: value for key, value in lines.attributes.items() if drawn.get(key) != value}


def with_edges(redraw: Callable[[Element], None], view: Element) -> None:
    """Run the renderer's *redraw* of *view*, then repaint its edge lines in the theme's text color and keep them on top.

    Edge lines given another stroke keep theirs.
    """
    from ...model.color import Color
    from ._constants import EDGE_COLOR
    from .materials import Flat

    redraw(view)
    lines = view.__dict__.get("_edges")
    if lines is None:
        return
    if lines.stroke == view.__dict__.get("_edge_stroke"):
        lines.stroke = view.__dict__["_edge_stroke"] = Color(Flat(EDGE_COLOR).rgb).hex
        view.__dict__.setdefault("_edge_look", {})["stroke"] = lines.attributes.get("stroke")
    if not any(child is lines for child in view.children):
        view.add(lines)


def edge_group(world: Node, camera: Camera, width: float, height: float, edges: EdgeLines, crease: float,
                hidden: HiddenEdges | None) -> Group | None:
    """The edge lines as a group: the hidden parts (dashed, faint) under the visible ones, in the theme's text color."""
    from ...model.color import Color
    from ._constants import EDGE_COLOR, EDGE_WIDTH, HIDDEN_EDGE_DASH, HIDDEN_EDGE_OPACITY
    from .materials import Flat
    from .render.edges import edge_parts

    parts = edge_parts(world, camera, width, height, edges=edges, crease=crease, hidden=hidden)
    if not len(parts.visible) and not len(parts.hidden):
        return None
    group = Group(fill="none", stroke=Color(Flat(EDGE_COLOR).rgb).hex, stroke_width=EDGE_WIDTH,
                  stroke_linecap="round", stroke_linejoin="round")
    if len(parts.hidden):
        group.add(Path(d=_segments_data(parts.hidden), stroke_dasharray=" ".join(f"{v:g}" for v in HIDDEN_EDGE_DASH),
                       opacity=HIDDEN_EDGE_OPACITY))
    if len(parts.visible):
        group.add(Path(d=_segments_data(parts.visible)))
    return group


def _segments_data(segments: np.ndarray) -> str:
    """Path data for viewport segments ``(N, 2, 2)``, joined into polylines where one ends where the next starts."""
    from ..._internal._numbers import format_number

    words: list[str] = []
    rounded = np.round(segments, 3) + 0.0
    last = None
    for (x0, y0), (x1, y1) in rounded.tolist():
        if last != (x0, y0):
            words.append(f"M{format_number(x0, 3)} {format_number(y0, 3)}")
        words.append(f"L{format_number(x1, 3)} {format_number(y1, 3)}")
        last = (x1, y1)
    return "".join(words)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
