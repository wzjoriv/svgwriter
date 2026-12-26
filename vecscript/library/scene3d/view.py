"""
:class:`View3D`: a world seen through a camera, drawn as an ordinary group of SVG paths.
"""

from __future__ import annotations

import warnings
from functools import partial
from typing import TYPE_CHECKING, Any, cast

import numpy as np

from ..._internal._component import component, keeps_constructor
from ..._internal._parts import STYLED, edited
from ..._internal._parts import remember as remember_drawing
from ..._internal._registry import chainable
from ...model.elements import Group, Path, Rect
from ._changes import count
from ._constants import (
    CREASE_ANGLE,
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    MAX_VECTOR_FACES,
    RASTER_DPI,
    SEAM_WIDTH,
)
from ._math import as_degrees, as_point_3d, as_points_3d, columns, transform_points
from ._previews import swatch
from ._units import inside, page_length, reading_unit
from ._view_drawing import (
    automatic,
    drawn_state,
    edge_group,
    redraw_themed,
    renderer_named,
    rerender,
    restyled_edges,
    settle_camera,
    with_edges,
)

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
        Points3DLike,
        View3DExport,
        Visibility3D,
    )
    from .camera import Camera
    from .materials import Material
    from .world import Node

__all__ = ["View3D"]


@component("scene3d.view", category="3d", preview=swatch)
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
    :meth:`Scene.build <vecscript.video.Scene.build>`) paints with it, even with a name only that theme's
    palette has.

    Parameters
    ----------
    world : Node
        What to draw: a :class:`~vecscript.scene3d.World`, or any node with what is below it.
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
        looking the same way it does (see :meth:`Camera.fit_to <vecscript.scene3d.Camera.fit_to>`; it changes
        the camera, once). Defaults to False.
    renderer : str, optional
        How the faces become SVG: ``"vector"`` draws a path per visible face (sharp, editable), ``"raster"``
        one picture of them at `dpi`, hidden surfaces resolved per pixel, with labels drawn on top as paths;
        any name in ``vs.registry.renderer3d`` works. Defaults to None: vector for worlds of at most
        `max_vector_faces` faces, raster above, with an :class:`~vecscript.errors.ExportLossWarning` saying so.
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
    >>> import vecscript as vs
    >>> from vecscript import scene3d
    >>> world = scene3d.World()
    >>> _ = world.add(scene3d.box())
    >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=4)
    >>> doc = vs.Document(200, 150)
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

        across, down = page_length(width, "view width"), page_length(height, "view height")
        if not (across > 0 and down > 0):
            raise ValueError(f"a view needs a positive size, got {width} by {height}")
        stroke = page_length(seam, "seam")
        if not stroke >= 0:
            raise ValueError(f"seam is a width of 0 or more, got {seam}")
        if not dpi > 0:
            raise ValueError(f"dpi is a positive number, got {dpi}")
        check_modes(visibility, hidden)
        crease = as_degrees(crease, "crease")
        check_edge_modes(edges, hidden_edges, crease)
        renderer_named(renderer)
        direction = None if light is None else [float(value) for value in as_point_3d(light, "light direction")]
        settle_camera(camera, world)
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
        self._renderer = renderer if renderer is not None else automatic(world, self._max_vector_faces)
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
        settle_camera(self._camera, self._world)
        now = drawn_state(self)
        if now != fields["_drawn_state"]:
            fields["_drawing"] = True
            try:
                self._draw()
            finally:
                fields["_drawing"] = False
            now = drawn_state(self)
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
            name = automatic(world, self._max_vector_faces, warn=name != "raster")
        render = renderer_named(name)
        paint = self._background if self._background is not None else getattr(world, "background", None)
        job = RenderJob(world, camera, across, down, visibility=self._options["visibility"],
                        hidden=self._options["hidden"], seam=self._options["seam"], light=self._light,
                        ground=getattr(world, "ground", None), dpi=self._dpi)
        with theme_probe() as themed, later_names() as waiting:
            drawn = render(job)
            lines = None if self._lines is None else edge_group(world, camera, across, down, *self._lines)
        if edited(self):
            from ..._internal._errors import ComponentWarning
            from ..._internal._losses import outside_stacklevel

            warnings.warn("View3D's drawing was edited (a face path changed) and its world, camera or materials "
                          "changed since, so drawing it again replaces those edits. Color the mesh (face_colors=) "
                          "or its material instead, or keep the drawing as plain SVG with view.plain().",
                          ComponentWarning, stacklevel=outside_stacklevel())
        restyled = restyled_edges(self)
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
            self._edge_look = dict(lines.attributes)
            lines.update(**restyled)
        self._shadow = drawn.shadow
        self._edges = lines
        self._renderer = name
        vars(self)[STYLED] = () if lines is None else (lines,)
        remember_drawing(self)
        if not remember:
            return
        if themed[0]:
            redraw = cast("Callable[[Element], None]", drawn.repaint or partial(rerender, render, job, backdrop))
            if lines is not None:
                redraw = partial(with_edges, redraw)
            token = self._drawn_by = object()
            remember_redraw(self, partial(redraw_themed, token, redraw), always=bool(waiting))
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
        lines = fields.get("_edges")
        fields[STYLED] = () if lines is None else (lines,)
        if "_drawn_state" in fields:
            fields["_drawn_state"] = drawn_state(twin)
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
        >>> from vecscript import scene3d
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
        >>> from vecscript import scene3d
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
        >>> from vecscript import scene3d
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
        >>> from vecscript import scene3d
        >>> camera = scene3d.OrthographicCamera()
        >>> view3_d = scene3d.View3D(scene3d.box(), camera)
        >>> view3_d.camera is camera
        True
        """
        return self._camera

    @chainable
    def fit(self, nodes: Node | Iterable[Node] | None = None) -> None:
        """Move the camera so the world (or *nodes*) fill the view again, looking the same way; return ``self``.

        ``fit=True`` frames the camera once, when the view is made; later moves of the camera (an orbit, a zoom)
        are kept. Call this after the world grew or moved to frame it anew: it changes the camera, so other
        views through the same camera follow.

        Parameters
        ----------
        nodes : Node or iterable of Node, optional
            What to frame, as for ``fit=``: some nodes of the world. Defaults to None, the whole world.

        Raises
        ------
        ValueError
            If there is nothing visible to frame.

        See Also
        --------
        Camera.fit_to : Frame nodes for a view of any shape.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> world = scene3d.World()
        >>> crate = world.add(scene3d.box())
        >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25)
        >>> view = scene3d.View3D(world, camera, width=200, height=150, fit=True)
        >>> _ = world.add(scene3d.box()).right_of(crate, gap=1)
        >>> len(view.faces)   # the new box stands out of the picture
        3
        >>> len(view.fit().faces)
        6
        """
        across, down = self._size
        settle_camera(self._camera, self._world)
        self._camera.fit_to(self._world if nodes is None else nodes, aspect=across / down)

    @property
    def renderer(self) -> str:
        """The name of the renderer that drew the view: the one asked for, or the one ``renderer=None`` picked.

        Examples
        --------
        >>> from vecscript import scene3d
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
        >>> from vecscript import scene3d
        >>> view3_d = scene3d.View3D(scene3d.sphere(segments=8, rings=4), scene3d.PerspectiveCamera())
        >>> len(view3_d.faces) > 0
        True
        """
        return [child for child in self.children if isinstance(child, Path)]

    @property
    def shadow(self) -> Group | None:
        """The shadows on the world's :class:`~vecscript.scene3d.Ground`, a group of paths; None when there are none.

        Examples
        --------
        >>> from vecscript import scene3d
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
        >>> from vecscript import scene3d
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
        >>> import vecscript as vs
        >>> from vecscript import scene3d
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
        settle_camera(self._camera, world)
        if node is not None and not any(each is node for each in world.walk()):
            raise ValueError("the node to outline is not in the view's world; outline nodes of the world the view shows")
        return view_silhouette(self, world if node is None else node)

    def project(self, point: Point3DLike) -> Point:
        """Where a world point shows in the view, in the view's parent coordinates.

        Use it to put flat elements (labels, callouts, shadows) on things in the world: the result
        follows the camera and the view's own transform, as the faces do.
        For many points, :meth:`project_points` is much faster than a call for each.

        Parameters
        ----------
        point : (float, float, float)
            A point in world coordinates: numbers in the world's unit, or lengths.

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
        >>> from vecscript import scene3d
        >>> camera = scene3d.PerspectiveCamera().orbit(distance=5)
        >>> view = scene3d.View3D(scene3d.box(), camera, width=200, height=100)
        >>> view.project((0, 0, 0))
        Point(x=100.0, y=50.0)
        >>> view.translate(10, 0).project((0, 0, 0))
        Point(x=110.0, y=50.0)
        """
        with inside(self._world):
            spot = as_point_3d(point)
        x, y = self._viewport(spot[None])[0]
        return self.matrix.map(float(x), float(y))

    def project_points(self, points: Points3DLike) -> np.ndarray:
        """Where many world points show in the view: :meth:`project` for all of them at once.

        The camera and the view are read once, so this is many times faster than projecting one point at a time.
        Each row equals what :meth:`project` gives for that point.

        Parameters
        ----------
        points : array_like
            An ``(N, 3)`` array, or a sequence of points as :meth:`project` takes them.

        Returns
        -------
        numpy.ndarray
            The points on the page, shape ``(N, 2)``, ready for ``vs.polygon`` or ``vs.polyline``.

        Raises
        ------
        ValueError
            If a point does not have three numbers.

        Examples
        --------
        >>> import vecscript as vs
        >>> from vecscript import scene3d
        >>> camera = scene3d.PerspectiveCamera().orbit(distance=5)
        >>> view = scene3d.View3D(scene3d.box(), camera, width=200, height=100)
        >>> view.project_points([(0, 0, 0), (0, 0, 2)]).tolist()
        [[100.0, 50.0], [100.0, 50.0]]
        >>> top = view.project_points([(-1, 0.5, 0), (1, 0.5, 0), (0, 1, 0)])
        >>> len(vs.polygon(top).points)
        3
        """
        with inside(self._world):
            spots = as_points_3d(points)
        x, y = self._viewport(spots).T
        matrix = self.matrix
        return columns(matrix.a * x + matrix.c * y + matrix.e, matrix.b * x + matrix.d * y + matrix.f)

    def _viewport(self, spots: np.ndarray) -> np.ndarray:
        """World points ``(N, 3)`` to the view's own coordinates ``(N, 2)``, before its transform."""
        from .render import to_viewport

        across, down = self._size
        # A stack of single rows: one (N, 3) product can differ in the last bit from a point projected alone.
        eye = transform_points(self._eye_matrix(), spots[:, None, :])[:, 0]
        return to_viewport(eye, self._camera, across / down, across, down)

    def _eye_matrix(self) -> np.ndarray:
        """The map from world to camera coordinates, with the camera settled into the world; kept until a 3D object
        changes or another unit is read."""
        camera, world = self._camera, self._world
        fields = vars(self)
        kept = fields.get("_eye")
        if kept is not None and kept[0] == count() and kept[1] is camera and kept[2] is world and kept[3] == reading_unit():
            return kept[4]  # type: ignore[no-any-return]
        settle_camera(camera, world)
        matrix = np.linalg.inv(np.asarray(camera.world_matrix))
        fields["_eye"] = (count(), camera, world, reading_unit(), matrix)
        return matrix

    def __vecscript_model3d__(self, view3d: View3DExport) -> dict[str, Any] | None:
        """The 3D model Office and HTML exports write in place of the drawing, or None to keep the drawing.

        A view is a model when the export's ``view3d`` is ``"model"`` (a :class:`~vecscript.Model3D` always is).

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
        >>> from vecscript import scene3d
        >>> view = scene3d.View3D(scene3d.box(), scene3d.PerspectiveCamera())
        >>> view.__vecscript_model3d__("picture") is None, view.__vecscript_model3d__("model")["glb"][:4]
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


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
