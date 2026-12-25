"""
:class:`View3D`: a world seen through a camera, drawn as an ordinary group of SVG paths.
"""

from __future__ import annotations

import math
from functools import partial
from typing import TYPE_CHECKING, Any, cast

import numpy as np

from ..._internal._component import component, keeps_constructor
from ...model.elements import Group, Path, Rect
from ._changes import count
from ._constants import (
    CREASE_ANGLE,
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    MAX_VECTOR_FACES,
    PREVIEW_AZIMUTH,
    PREVIEW_ELEVATION,
    PREVIEW_FOV,
    PREVIEW_MARGIN,
    PREVIEW_SIZE,
    RASTER_DPI,
    SEAM_WIDTH,
)
from ._math import as_degrees, as_point_3d, transform_points, world_length

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from ...model.elements.core import Element
    from ...model.transform import Point
    from ...types import (
        AngleLike,
        AttrValue,
        Child,
        ColorLike,
        EdgeLines,
        HiddenEdges,
        HiddenFaces,
        LengthLike,
        Point3DLike,
        View3DExport,
        Visibility3D,
    )
    from .camera import Camera
    from .materials import Material
    from .renderers import RenderJob, RenderResult
    from .world import Node

__all__ = ["View3D"]


def _swatch() -> View3D:
    return _framing(_sample_world())


@component("scene3d.view", category="3d", preview=_swatch)
class View3D(Group):
    """A 3D world rendered from a camera into a ``width`` by ``height`` box at the origin.

    The view is a group: one ``<path>`` per visible face, painted back to front, over a rectangle the size
    of the view when a background paints it (a view with nothing to draw keeps an unpainted one, so it still has
    its size), so it places, aligns, scales and exports like any element; without a background it measures as the
    faces it shows. It draws when it is first written, measured, shown or read (its children, faces or
    attributes), and draws again the next time after its world, camera or materials change, so later moves show:
    edits to the face paths last until then. A copy (:meth:`clone`) gets its own copy of the world and camera,
    and stays as it was. Materials named by palette color (``Lambert("accent")``) follow the theme of the
    document the view is written in, so a view made before that theme is in effect (in
    :meth:`Scene.build <svgwriter.video.Scene.build>`) paints with it, even with a name only that theme's
    palette has.

    Parameters
    ----------
    world : Node
        What to draw: a :class:`~svgwriter.scene3d.World`, or any node with what is below it.
    camera : Camera
        Where to look from.
    width, height : float or length, optional
        Size of the view in user units, or lengths with an absolute unit (``"8cm"``). Default to 400 by 300.
    background : color, optional
        Paint behind the world. Defaults to None, the world's own background (none if it has none).
    visibility : {"exact", "sort"}, optional
        How faces are put in order. ``"exact"`` cuts faces along each other's planes so the order is
        right for any scene, including faces that pass through each other and objects that overlap in a
        cycle; the cuts depend on the world only, so moving just the camera reuses them. ``"sort"``
        paints faces by their farthest corner: faster, right for separate solids on a floor, wrong where
        faces interleave. Defaults to ``"exact"``.
    hidden : {"drop", "keep"}, optional
        Faces wholly covered by opaque faces in front are left out (``"drop"``), or kept beneath them,
        for editing the drawing later (``"keep"``). Defaults to ``"drop"``.
    seam : float or length, optional
        Width in user units of the same-color stroke around opaque faces that hides hairline gaps
        between neighbors; 0 for none. See-through faces never get it. The width and joins are set once on
        the view (its ``stroke_width``), each face only names its color; a view drawn smaller than its
        size thins the stroke with it, so give it a wider seam (``seam=0.75 / scale``). Defaults to 0.75.
    light : (float, float, float), optional
        Direction towards the light in world coordinates, so the lit side stays put as the camera moves
        (``(1, 0, 0)``: light from the right of the world). Defaults to None, the key light that moves with
        the camera (above, to the left of and in front of it).
    fit : bool, Node or list of Node, optional
        Move the camera now, when the view is made, so the world (``True``) or the given nodes fill the view,
        looking the same way it does (see :meth:`Camera.fit_to <svgwriter.scene3d.Camera.fit_to>`; it changes
        the camera, once). Defaults to False.
    renderer : str, optional
        How the faces become SVG: ``"vector"`` draws a path per visible face (sharp, editable), ``"raster"``
        one picture of them at `dpi`, hidden surfaces resolved per pixel, with labels drawn on top as paths;
        any name in ``svg.registry.renderer3d`` works. Defaults to None: vector for worlds of at most
        `max_vector_faces` faces, raster above, with an :class:`~svgwriter.errors.ExportLossWarning` saying so.
    max_vector_faces : int, optional
        The most faces drawn as paths when `renderer` is None. Defaults to 20,000.
    dpi : float, optional
        Pixels per inch of the raster renderer's picture, 96 user units to the inch. Defaults to 192
        (2 pixels per user unit).
    edges : {"silhouette", "crease", "all"}, optional
        Draw lines along edges over the faces, as a pen drawing would: ``"silhouette"`` the outlines (where a
        surface turns away, and open borders), ``"crease"`` those and the folds sharper than *crease*,
        ``"all"`` every edge (a wireframe of what shows). Lines hidden by opaque faces are left out, or
        dashed with *hidden_edges*. They paint in the theme's text color; restyle :attr:`edges`.
        Defaults to None, no lines.
    crease : float or angle, optional
        The angle in degrees between two faces beyond which their shared edge is a crease. Defaults to 30.
    hidden_edges : {"dashed"}, optional
        Also draw the hidden parts of the edge lines, dashed and faint (a technical drawing's hidden lines).
        Defaults to None.
    **kwargs
        Presentation, core and other SVG attributes of the group in Python spelling (``id``, ``opacity``...).

    Raises
    ------
    ValueError
        If the size or `dpi` is not positive, the seam is negative, a mode is unknown, `fit` finds nothing to
        frame, or the light direction is not three numbers.
    UnknownNameError
        If `renderer` names no registered renderer.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> world = scene3d.World()
    >>> _ = world.add(scene3d.box())
    >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=4)
    >>> doc = svg.Document(200, 150)
    >>> view = doc.add(scene3d.View3D(world, camera, width=200, height=150))
    >>> view.tag, len(view.faces)
    ('g', 3)
    >>> view.bbox.width < 200
    True
    >>> filled = doc.add(scene3d.View3D(world, camera, width=200, height=150, background="white"))
    >>> filled.bbox
    BBox(x=0.0, y=0.0, width=200.0, height=150.0)

    Moving things after the view is made shows in it:

    >>> narrow = view.bbox.width
    >>> crate = world.add(scene3d.box()).right_of(world.children[0], gap=0.5)
    >>> view.bbox.width > narrow
    True

    ``fit=True`` frames the world from the camera's direction, however far away it stood:

    >>> far = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=40)
    >>> framed = scene3d.View3D(scene3d.box(), far, width=200, height=150, fit=True)
    >>> round(framed.bbox.height)   # 150 less the 5% margin above and below
    135

    Notes
    -----
    A saved file keeps the world, the camera and the options next to the face paths, so opening it gives
    a view again (with :attr:`world` and :attr:`camera`); a view changed by another program opens as a
    plain group of the paths it shows.
    """

    _world: Node
    _camera: Camera
    _size: tuple[float, float]
    _background: ColorLike | None
    _options: dict[str, Any]
    _renderer: str

    def __init__(self, world: Node, camera: Camera, *, width: LengthLike = DEFAULT_WIDTH,
                 height: LengthLike = DEFAULT_HEIGHT, background: ColorLike | None = None,
                 visibility: Visibility3D = "exact", hidden: HiddenFaces = "drop", seam: LengthLike = SEAM_WIDTH,
                 fit: bool | Node | Iterable[Node] = False, light: Point3DLike | None = None,
                 renderer: str | None = None, max_vector_faces: int = MAX_VECTOR_FACES, dpi: float = RASTER_DPI,
                 edges: EdgeLines | None = None, crease: AngleLike = CREASE_ANGLE, hidden_edges: HiddenEdges | None = None,
                 **kwargs: Any) -> None:
        from .render import check_modes
        from .render.edges import check_edge_modes

        across, down = world_length(width, "view width"), world_length(height, "view height")
        if not (across > 0 and down > 0):
            raise ValueError(f"a view needs a positive size, got {width} by {height}")
        stroke = world_length(seam, "seam")
        if not stroke >= 0:
            raise ValueError(f"seam is a width of 0 or more, got {seam}")
        if not dpi > 0:
            raise ValueError(f"dpi is a positive number, got {dpi}")
        check_modes(visibility, hidden)
        crease = as_degrees(crease, "crease")
        check_edge_modes(edges, hidden_edges, crease)
        _renderer(renderer)
        direction = None if light is None else [float(value) for value in as_point_3d(light, "light direction")]
        if fit is not False:
            camera.fit_to(world if fit is True else fit, aspect=across / down)  # type: ignore[arg-type]
        super().__init__(**kwargs)
        self._world = world
        self._camera = camera
        self._size = (across, down)
        self._background = background
        self._asked = renderer
        self._max_vector_faces = int(max_vector_faces)
        self._dpi = float(dpi)
        self._lines = None if edges is None else (edges, float(crease), hidden_edges)
        self._light = light
        self._renderer = renderer if renderer is not None else _automatic(world, self._max_vector_faces)
        self._options = {"visibility": visibility, "hidden": hidden, "seam": stroke}
        if direction is not None:
            self._options["light"] = direction
        if renderer is not None:
            self._options["renderer"] = renderer
        if max_vector_faces != MAX_VECTOR_FACES:
            self._options["max_vector_faces"] = int(max_vector_faces)
        if dpi != RASTER_DPI:
            self._options["dpi"] = float(dpi)
        if edges is not None:
            self._options.update(edges=edges, crease=float(crease), hidden_edges=hidden_edges)
        self._drawn_state = None

    def _refresh(self) -> None:
        """Draw the view again if its world, its camera or what they hold changed since it was last drawn."""
        fields = vars(self)
        if fields.get("_seen") == count() or fields.get("_drawing") or "_drawn_state" not in fields:
            return
        now = _state(self)
        if now != fields["_drawn_state"]:
            fields["_drawing"] = True
            try:
                self._draw()
            finally:
                fields["_drawing"] = False
            now = _state(self)
        fields["_drawn_state"] = now
        fields["_seen"] = count()

    def _draw(self, *, remember: bool = True) -> None:
        """Render the world into the view's children, replacing what was drawn before.

        With *remember*, a drawing that read the theme is marked to be drawn again under a document's theme.
        """
        from ...model.theme.theme import forget_redraw, remember_redraw, theme_probe
        from .materials import later_names
        from .renderers import RenderJob

        world, camera = self._world, self._camera
        across, down = self._size
        name = self._renderer
        if self._asked is None and self.__dict__.get("_drawn_state") is not None:
            name = _automatic(world, self._max_vector_faces, warn=name != "raster")
        render = _renderer(name)
        paint = self._background if self._background is not None else getattr(world, "background", None)
        job = RenderJob(world, camera, across, down, visibility=self._options["visibility"],
                        hidden=self._options["hidden"], seam=self._options["seam"], light=self._light,
                        ground=getattr(world, "ground", None), dpi=self._dpi)
        with theme_probe() as themed, later_names() as waiting:
            drawn = render(job)
            lines = None if self._lines is None else _edge_group(world, camera, across, down, *self._lines)
        self.clear()
        backdrop = None
        if paint is not None or not drawn.children:
            backdrop = self.add(Rect(0, 0, across, down, fill="none" if paint is None else paint))
        self._paint_attributes(drawn.attributes)
        for child in drawn.children:
            self.add(child)
        if lines is not None:
            self.add(lines)
            self._edge_stroke = lines.stroke
        self._shadow = drawn.shadow
        self._edges = lines
        self._renderer = name
        if not remember:
            return
        if themed[0]:
            redraw = cast("Callable[[Element], None]", drawn.repaint or partial(_rerender, render, job, backdrop))
            if lines is not None:
                redraw = partial(_with_edges, redraw)
            token = self._drawn_by = object()
            remember_redraw(self, partial(_redraw_themed, token, redraw), always=bool(waiting))
        else:
            forget_redraw(self)

    def _paint_attributes(self, wanted: dict[str, Any]) -> None:
        """Set the renderer's group attributes the view was not given, taking back first the ones a former
        drawing set that nobody changed since."""
        attributes = self.attributes
        for key, value in self.__dict__.get("_drawn_attributes", {}).items():
            if attributes.get(key) is value:
                del attributes[key]
        added = {key: value for key, value in wanted.items() if key not in attributes}
        attributes.update(added)
        self._drawn_attributes = added

    def _duplicate(self) -> Element:
        """A copy drawn as this view is now, with its own copy of the world and camera.

        Later changes to this view's world leave the copy as it was, as with any copy of an element.
        """
        import copy

        self._refresh()
        twin = cast("View3D", super()._duplicate())
        world, camera = copy.deepcopy((self._world, self._camera))
        fields = vars(twin)
        fields["_world"], fields["_camera"] = world, camera
        fields.pop("_drawn_by", None)
        for name in ("_shadow", "_edges"):
            mine = self.__dict__.get(name)
            if mine is not None:
                fields[name] = next(copied for original, copied in zip(self.iter(), twin.iter(), strict=True)
                                    if original is mine)
        if "_drawn_state" in fields:
            fields["_drawn_state"] = _state(twin)
            fields["_seen"] = count()
        return twin

    def to_params(self) -> dict[str, Any] | None:
        """The world, camera, size, background and options as data (saved in SVG files, so the view opens as itself).

        Returns
        -------
        dict or None
            The parameters; None for a subclass with its own constructor.

        Raises
        ------
        TypeError
            If a node is not a built-in node class or a material's class is not registered.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> view = scene3d.View3D(scene3d.box(), scene3d.PerspectiveCamera(), width=80, height=60)
        >>> sorted(view.to_params()), view.to_params()["world"]["kind"]
        (['background', 'camera', 'height', 'hidden', 'materials', 'seam', 'visibility', 'width', 'world'], 'mesh')
        """
        if not keeps_constructor(self):
            return None
        from ._saved import camera_data, material_data, node_data, value_data

        materials: list[Material] = []
        world = node_data(self._world, materials)
        camera = camera_data(self._camera, self._world, materials)
        return {"world": world, "camera": camera, "materials": [material_data(item) for item in materials],
                "width": self._size[0], "height": self._size[1], "background": value_data(self._background),
                **self._options}

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> View3D:
        """Build a view from :meth:`to_params` data.

        Parameters
        ----------
        params : dict
            The saved parameters.

        Returns
        -------
        View3D
            The view, drawn again from the saved world and camera.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> view = scene3d.View3D(scene3d.sphere(), scene3d.PerspectiveCamera(), width=80, height=60)
        >>> copy = scene3d.View3D.from_params(view.to_params())
        >>> copy.to_string() == view.to_string()
        True
        """
        from ._saved import read_camera, read_material, read_node, read_value

        rest = dict(params)
        materials = [read_material(item) for item in rest.pop("materials")]
        world = read_node(rest.pop("world"), materials)
        camera = read_camera(rest.pop("camera"), world, materials)
        return cls(world, camera, width=rest.pop("width"), height=rest.pop("height"),
                   background=read_value(rest.pop("background", None)), **rest)

    @property
    def world(self) -> Node:
        """The node the view draws.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> ball = scene3d.sphere()
        >>> view3_d = scene3d.View3D(ball, scene3d.PerspectiveCamera())
        >>> view3_d.world is ball
        True
        """
        return self._world

    @property
    def camera(self) -> Camera:
        """The camera the view looks through.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> camera = scene3d.OrthographicCamera()
        >>> view3_d = scene3d.View3D(scene3d.box(), camera)
        >>> view3_d.camera is camera
        True
        """
        return self._camera

    @property
    def renderer(self) -> str:
        """The name of the renderer that drew the view: the one asked for, or the one ``renderer=None`` picked.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> view3_d = scene3d.View3D(scene3d.box(), scene3d.PerspectiveCamera())
        >>> view3_d.renderer
        'vector'
        """
        self._refresh()
        return self._renderer

    @property
    def faces(self) -> list[Path]:
        """The face paths, in painting order (farthest first).

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> view3_d = scene3d.View3D(scene3d.sphere(segments=8, rings=4), scene3d.PerspectiveCamera())
        >>> len(view3_d.faces) > 0
        True
        """
        return [child for child in self.children if isinstance(child, Path)]

    @property
    def shadow(self) -> Group | None:
        """The shadows on the world's :class:`~svgwriter.scene3d.Ground`, a group of paths; None when there are none.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> world = scene3d.World(ground=0)
        >>> _ = world.add(scene3d.sphere()).translate(0, 1, 0)
        >>> camera = scene3d.PerspectiveCamera().orbit(elevation=35, distance=6)
        >>> scene3d.View3D(world, camera).shadow.opacity
        0.3
        >>> view3_d = scene3d.View3D(scene3d.sphere(), camera)
        >>> view3_d.shadow is None
        True
        """
        self._refresh()
        return self._shadow

    @property
    def edges(self) -> Group | None:
        """The edge lines (``edges=``), a group of paths painted over the faces; None without them.

        The group holds one path of the lines that show and, with ``hidden_edges="dashed"``, one of the
        hidden parts below it; restyle it like any group (``view.edges.stroke = "navy"``).

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=4)
        >>> drawing = scene3d.View3D(scene3d.box(), camera, edges="crease", hidden_edges="dashed")
        >>> [path.stroke_dasharray for path in drawing.edges]
        ['3 2', None]
        >>> scene3d.View3D(scene3d.box(), camera).edges is None
        True
        """
        self._refresh()
        return self.__dict__.get("_edges")

    def silhouette(self, node: Node | None = None) -> Path:
        """The outline of *node* (or of the whole world) as the view shows it: one flat path, holes included.

        Use it for a sticker cut line, a glow or a mask that follows a 3D object, or a 2D shadow. The outline
        is the union of the node's faces turned to the camera, whatever stands in front of it, cut to the
        view's box.

        Parameters
        ----------
        node : Node, optional
            What to outline; it must be in the view's world. Defaults to None, the whole world.

        Returns
        -------
        Path
            The outline, in the view's parent coordinates (where :meth:`project` puts points).

        Raises
        ------
        ValueError
            If *node* is not in the view's world.

        Examples
        --------
        >>> import svgwriter as svg
        >>> from svgwriter import scene3d
        >>> world = scene3d.World()
        >>> ball = world.add(scene3d.sphere())
        >>> view = scene3d.View3D(world, scene3d.PerspectiveCamera().orbit(distance=4), width=200, height=200)
        >>> outline = view.silhouette(ball)
        >>> box = outline.bbox
        >>> round(box.x + box.width / 2), round(box.y + box.height / 2)
        (100, 100)
        """
        from ._silhouette import view_silhouette

        world = self._world
        if node is not None and not any(each is node for each in world.walk()):
            raise ValueError("the node to outline is not in the view's world; outline nodes of the world the view shows")
        return view_silhouette(self, world if node is None else node)

    def project(self, point: Point3DLike) -> Point:
        """Where a world point shows in the view, in the view's parent coordinates.

        Use it to put flat elements (labels, callouts, shadows) on things in the world: the result
        follows the camera and the view's own transform, as the faces do.

        Parameters
        ----------
        point : (float, float, float)
            A point in world coordinates.

        Returns
        -------
        Point
            The point on the page; inside the view's box when the camera sees it.

        Raises
        ------
        ValueError
            If *point* does not have three numbers.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> camera = scene3d.PerspectiveCamera().orbit(distance=5)
        >>> view = scene3d.View3D(scene3d.box(), camera, width=200, height=100)
        >>> view.project((0, 0, 0))
        Point(x=100.0, y=50.0)
        >>> view.translate(10, 0).project((0, 0, 0))
        Point(x=110.0, y=50.0)
        """
        from .render import to_viewport

        across, down = self._size
        eye = transform_points(np.linalg.inv(np.asarray(self._camera.world_matrix)), as_point_3d(point)[None])
        x, y = to_viewport(eye, self._camera, across / down, across, down)[0]
        return self.matrix.map(float(x), float(y))

    def __svgwriter_model3d__(self, view3d: View3DExport) -> dict[str, Any] | None:
        """The 3D model Office and HTML exports write in place of the drawing, or None to keep the drawing.

        A view is a model when the export's ``view3d`` is ``"model"`` (a :class:`~svgwriter.Model3D` always is).

        Parameters
        ----------
        view3d : {"picture", "model"}
            The export's ``view3d`` option.

        Returns
        -------
        dict or None
            ``"glb"``: the model's GLB file, and ``"viewer"``: the camera, light and model for a page's viewer.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> view = scene3d.View3D(scene3d.box(), scene3d.PerspectiveCamera())
        >>> view.__svgwriter_model3d__("picture") is None, view.__svgwriter_model3d__("model")["glb"][:4]
        (True, b'glTF')
        """
        from ._web import model_data

        return model_data(self) if view3d == "model" else None


def _read_children(self: View3D) -> list[Child]:
    self._refresh()
    return vars(self)["children"]


def _write_children(self: View3D, value: list[Child]) -> None:
    vars(self)["children"] = value


def _read_attributes(self: View3D) -> dict[str, AttrValue]:
    self._refresh()
    return vars(self)["attributes"]


def _write_attributes(self: View3D, value: dict[str, AttrValue]) -> None:
    vars(self)["attributes"] = value


setattr(View3D, "children", property(_read_children, _write_children,  # noqa: B010
                                     doc="The drawn children, drawn first when the world or camera changed since."))
setattr(View3D, "attributes", property(_read_attributes, _write_attributes,  # noqa: B010
                                       doc="The group's attributes, the renderer's included, drawn first as children are."))


def _renderer(name: str | None) -> Callable[[RenderJob], RenderResult]:
    """The registered 3D renderer called *name* (the vector one for None); unknown names raise with the closest ones."""
    from ..._internal._presets import RENDERERS3D

    if name is not None and not isinstance(name, str):
        raise TypeError(f"renderer is a registered renderer name, got {name!r}")
    return RENDERERS3D.get("vector" if name is None else name)


def _automatic(world: Node, limit: int, *, warn: bool = True) -> str:
    """``"vector"`` for a world of at most *limit* faces, else ``"raster"``, warning (with *warn*) that the view switched."""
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


def _state(view: View3D) -> tuple[Any, ...]:
    """What *view* draws from now: its world, and its camera with the nodes the camera hangs from."""
    from ._changes import state, version

    camera = view.camera
    holders = []
    node = camera.parent
    while node is not None:
        holders.append(node)
        node = node.parent
    return (state(view.world, camera), tuple((id(holder), version(holder)) for holder in holders))


def _redraw_themed(token: object, redraw: Callable[[Element], None], view: Element) -> None:
    """Paint *view* again under the theme in effect: with *redraw* when it is the drawing that made it, else (a copy)
    by drawing the copy's own world again."""
    if view.__dict__.get("_drawn_by") is token:
        redraw(view)
    else:
        cast("View3D", view)._draw(remember=False)


def _rerender(render: Callable[[RenderJob], RenderResult], job: RenderJob, backdrop: Rect | None, view: Element) -> None:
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


def _framing(root: Node, size: float = PREVIEW_SIZE, renderer: str | None = None) -> View3D:
    """*root* from the preview angle, close enough that its meshes fill the view."""
    from .camera import PerspectiveCamera
    from .render.project import collect

    points = [transform_points(matrix, mesh.vertices) for mesh, matrix in collect(root)]
    cloud = np.concatenate(points) if points else np.zeros((1, 3))
    center = (cloud.max(axis=0) + cloud.min(axis=0)) / 2
    radius = max(float(np.linalg.norm(cloud - center, axis=1).max()), 1.0 if not points else 1e-6)
    distance = radius * PREVIEW_MARGIN / math.sin(math.radians(PREVIEW_FOV) / 2)
    camera = PerspectiveCamera(fov=PREVIEW_FOV).orbit(azimuth=PREVIEW_AZIMUTH, elevation=PREVIEW_ELEVATION,
                                                      distance=distance, target=center)
    return View3D(root, camera, width=size, height=size, renderer=renderer)


def preview(node: Node) -> View3D:
    """The picture of a node: it and its children, framed from above and to the right.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.view import preview
    >>> len(preview(scene3d.box()).faces)
    3
    """
    return _framing(node)


def _sample_world() -> Node:
    from .mesh.primitives import box, plane, sphere
    from .world import World

    world = World()
    world.add(plane(4, 4, name="floor"))
    world.add(box(name="box")).translate(-0.7, 0.5, 0)
    world.add(sphere(name="ball")).translate(0.8, 0.5, 0.3)
    return world


def camera_preview(camera: Camera) -> View3D:
    """A floor, a box and a ball near the origin, seen through *camera*.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.view import camera_preview
    >>> len(camera_preview(scene3d.PerspectiveCamera(position=(3, 3, 5))).faces) > 3
    True
    """
    return View3D(_sample_world(), camera, width=PREVIEW_SIZE, height=PREVIEW_SIZE)


def renderer_preview(name: str) -> View3D:
    """A floor, a box and a ball drawn by the renderer called *name*.

    Examples
    --------
    >>> from svgwriter.library.scene3d.view import renderer_preview
    >>> renderer_preview("vector").renderer
    'vector'
    """
    return _framing(_sample_world(), renderer=name)


def material_preview(material: Material) -> View3D:
    """A box and a ball painted with *material*.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.view import material_preview
    >>> len(material_preview(scene3d.Flat("gold")).faces) > 3
    True
    """
    from .mesh.primitives import box, sphere
    from .world import Group3D

    pair = Group3D()
    pair.add(box(material=material)).translate(-0.7, 0, 0)
    pair.add(sphere(material=material)).translate(0.7, 0, 0)
    return _framing(pair)

def _with_edges(redraw: Callable[[Element], None], view: Element) -> None:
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
    if not any(child is lines for child in view.children):
        view.add(lines)


def _edge_group(world: Node, camera: Camera, width: float, height: float, edges: EdgeLines, crease: float,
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
