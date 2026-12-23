"""
The 3D scene graph: :class:`Node` (a 4x4 transform with children), :class:`Group3D` and the root :class:`World`.

The world is right-handed with y up: x to the right, y up and z towards a viewer looking from the front.
Every node keeps its transform as :attr:`Node.t`, a :class:`~svgwriter.Matrix3D` mapping its own
coordinates into its parent's.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from numbers import Real
from typing import TYPE_CHECKING, Any, TypeVar, overload

import numpy as np

from ..._internal._pictured import Pictured
from ..._internal._registry import chainable
from ...model.transform.matrix3d import Matrix3D
from ...model.units import Angle
from ._constants import (
    ALIGN_SHARE,
    ALIGNMENTS,
    AXES,
    CENTER,
    DEFAULT_UP,
    SHADOW_BLUR,
    SHADOW_KINDS,
    SHADOW_OPACITY,
)
from ._math import as_matrix_3d, as_point_3d, frame_at, transform_points

if TYPE_CHECKING:
    from pathlib import Path

    from ...types import AngleLike, ArrayLike, ColorLike, GroundShadow, PathLike, Point3DLike
    from .formats import MeshSource
    from .layout import Align

__all__ = ["Ground", "Group3D", "Node", "World", "mesh_points", "placed"]

N = TypeVar("N", bound="Node")


class Node(Pictured):
    """Anything placed in a 3D world: a transform :attr:`t` relative to its parent, and children.

    The transform methods change the node in place and return it, like those of 2D elements. Turns and
    scales pivot on the node's own origin (:attr:`position`), so a moved box spins where it stands.

    Parameters
    ----------
    name : str, optional
        A name to find the node by (``world["lid"]``). Defaults to None.
    visible : bool, optional
        Whether the node and its children are drawn. Defaults to True.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> node = scene3d.Node(name="pivot").translate(1, 2, 3).rotate_y(90)
    >>> node.position
    (1.0, 2.0, 3.0)
    """

    def __init__(self, *, name: str | None = None, visible: bool = True) -> None:
        self.name = name
        self.visible = visible
        self.t: Matrix3D = Matrix3D()
        self.parent: Node | None = None
        self.children: list[Node] = []
        self._source: tuple[MeshSource, tuple[Any, ...]] | None = None

    def __svgwriter__(self) -> Any:
        """The node and its children from a camera that frames them (``doc.add(node)``, notebook display)."""
        from .view import preview

        return preview(self)

    def __repr__(self) -> str:
        label = f" {self.name!r}" if self.name else ""
        return f"<{type(self).__name__}{label} with {len(self.children)} children>"

    def __iter__(self) -> Iterator[Node]:
        return iter(self.children)

    def __len__(self) -> int:
        return len(self.children)

    def __getitem__(self, name: str) -> Node:
        """The first node named *name* below this one, depth first.

        Raises
        ------
        KeyError
            If no node below has that name.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> world = scene3d.World()
        >>> lid = world.add(scene3d.box(name="lid"))
        >>> world["lid"] is lid
        True
        """
        for node in self.walk():
            if node is not self and node.name == name:
                return node
        raise KeyError(f"no node named {name!r} below {self!r}")

    @overload
    def add(self, node: N, /) -> N: ...
    @overload
    def add(self, first: Node, second: Node, /, *more: Node) -> list[Node]: ...
    def add(self, *nodes: Node) -> Node | list[Node]:
        """Make *nodes* children of this one (moving them from any other parent) and return them.

        Parameters
        ----------
        *nodes : Node
            The children, in order.

        Returns
        -------
        Node or list of Node
            The node for one, so calls can go on with it, or a list of the nodes for several.

        Raises
        ------
        TypeError
            If no node is given.
        ValueError
            If a node is this node or one of its ancestors.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> world = scene3d.World()
        >>> world.add(scene3d.sphere()).translate(0, 1, 0).position
        (0.0, 1.0, 0.0)
        >>> len(world.add(scene3d.box(), scene3d.sphere()))
        2
        """
        if len(nodes) == 1:
            return self._add(nodes[0])
        if not nodes:
            raise TypeError("add() needs at least one node")
        return [self._add(node) for node in nodes]

    def _add(self, node: N) -> N:
        ancestor: Node | None = self
        while ancestor is not None:
            if ancestor is node:
                raise ValueError("a node cannot be added below itself")
            ancestor = ancestor.parent
        if node.parent is not None:
            node.parent.remove(node)
        node.parent = self
        self.children.append(node)
        return node

    def remove(self, node: Node) -> Node:
        """Take the child *node* out of this one and return it.

        Raises
        ------
        ValueError
            If *node* is not a child of this node.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> world = scene3d.World()
        >>> ball = world.add(scene3d.sphere())
        >>> world.remove(ball) is ball, len(world)
        (True, 0)
        """
        if node.parent is not self:
            raise ValueError(f"{node!r} is not a child of {self!r}")
        self.children.remove(node)
        node.parent = None
        return node

    def walk(self) -> Iterator[Node]:
        """This node and every node below it, depth first.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> world = scene3d.World()
        >>> _ = world.add(scene3d.Group3D()).add(scene3d.box())
        >>> [type(node).__name__ for node in world.walk()]
        ['World', 'Group3D', 'Mesh']
        """
        yield self
        for child in self.children:
            yield from child.walk()

    @property
    def source(self) -> MeshSource | None:
        """The model file this node was read from, while it and everything below it are as read; else None.

        Saving or exporting the node unchanged in the file's own format, with no options, writes the file's
        own bytes (and the files it named beside it), so nothing is lost on the way back out.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> part = scene3d.load(scene3d.box().export("ply"))
        >>> part.source.format
        'ply'
        >>> part.translate(1, 0, 0).source is None
        True
        """
        from ._files import source_of

        return source_of(self)

    def save(self, path: PathLike, format: str | None = None, **options: Any) -> Path:
        """Write this node and everything below it to a 3D model file, as seen from its parent.

        Parameters
        ----------
        path : path
            The file; its extension picks the format unless *format* is given. Files the format keeps
            beside it (an OBJ's ``.mtl``) are written into the same folder.
        format : str, optional
            A name of ``svg.registry.mesh_format`` (``"glb"``, ``"gltf"``, ``"obj"``, ``"stl"``, ``"ply"``).
            Defaults to None, from the extension.
        **options
            The format's options: ``ascii=True`` for text STL and PLY files.

        Returns
        -------
        pathlib.Path
            The file written.

        Raises
        ------
        ValueError
            If the format can't be told from the extension or only reads files.

        See Also
        --------
        export : The file contents as bytes.
        svgwriter.scene3d.load : Read a model file.

        Examples
        --------
        >>> import os, tempfile
        >>> from svgwriter import scene3d
        >>> folder = tempfile.mkdtemp()
        >>> scene3d.sphere(name="ball").save(os.path.join(folder, "ball.glb")).name
        'ball.glb'
        >>> scene3d.load(os.path.join(folder, "ball.glb")).name
        'ball'
        """
        from ._files import save_node

        return save_node(self, path, format, **options)

    def export(self, format: str, **options: Any) -> bytes:
        """This node and everything below it as the contents of a 3D model file, as seen from its parent.

        Parameters
        ----------
        format : str
            A name of ``svg.registry.mesh_format`` (``"glb"``, ``"gltf"``, ``"obj"``, ``"stl"``, ``"ply"``).
        **options
            The format's options: ``ascii=True`` for text STL and PLY files.

        Returns
        -------
        bytes
            The file contents. Formats that keep parts in files beside the main one (an OBJ's colors in a
            ``.mtl``) leave them out; :meth:`save` writes them.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.box().export("glb")[:4]
        b'glTF'
        """
        from ._files import export_node

        return export_node(self, format, **options)

    @property
    def world_matrix(self) -> Matrix3D:
        """The map from this node's coordinates to the world's: its own :attr:`t` after every ancestor's.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> outer = scene3d.Group3D().translate(1, 0, 0)
        >>> inner = outer.add(scene3d.Node().translate(0, 2, 0))
        >>> inner.world_matrix.values[3], inner.world_matrix.values[7]
        (1.0, 2.0)
        """
        matrix = self.t
        child, node = self, self.parent
        while node is not None:
            slot = node._slot(child)
            matrix = node.t @ (matrix if slot is None else Matrix3D.from_array(slot) @ matrix)
            child, node = node, node.parent
        return matrix

    @property
    def bounds(self) -> tuple[tuple[float, float, float], tuple[float, float, float]] | None:
        """The smallest box around the node's visible meshes, in its parent's coordinates.

        The box includes the node's transform and, inside a layout such as :class:`~svgwriter.scene3d.Stack3D`,
        where the layout places it.

        Returns
        -------
        tuple of (float, float, float), or None
            The lowest and the highest corner, or None when nothing visible is at or below the node.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.box(2, 1, 1).translate(0, 0.5, 0).bounds
        ((-1.0, 0.0, -0.5), (1.0, 1.0, 0.5))
        >>> scene3d.Group3D().bounds is None
        True
        """
        slot = None if self.parent is None else self.parent._slot(self)
        points = mesh_points(self, np.eye(4) if slot is None else slot)
        if points is None:
            return None
        low, high = points.min(axis=0), points.max(axis=0)
        return (tuple(float(v) + 0.0 for v in low), tuple(float(v) + 0.0 for v in high))  # type: ignore[return-value]

    def _slots(self) -> list[np.ndarray] | None:
        """Where this node places each child on top of the child's own transform, or None to leave them be."""
        return None

    def _slot(self, child: Node) -> np.ndarray | None:
        slots = self._slots()
        if slots is None:
            return None
        return next(slot for each, slot in zip(self.children, slots, strict=True) if each is child)

    @property
    def position(self) -> tuple[float, float, float]:
        """Where the node's origin sits in its parent's coordinates.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.Node().translate(2, 0, -1).position
        (2.0, 0.0, -1.0)
        """
        values = self.t.values
        return (values[3] + 0.0, values[7] + 0.0, values[11] + 0.0)

    @property
    def world_position(self) -> tuple[float, float, float]:
        """Where the node's origin sits in the world, after every ancestor's transform and layout.

        See Also
        --------
        position : The same point in the parent's coordinates.
        world_point : A point on the node's box in the world.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> outer = scene3d.Group3D().translate(1, 0, 0)
        >>> outer.add(scene3d.Node().translate(0, 2, 0)).world_position
        (1.0, 2.0, 0.0)
        """
        values = self.world_matrix.values
        return (values[3] + 0.0, values[7] + 0.0, values[11] + 0.0)

    @property
    def world_bounds(self) -> tuple[tuple[float, float, float], tuple[float, float, float]] | None:
        """The smallest box around the node's visible meshes, in world coordinates.

        :attr:`bounds` is in the parent's coordinates; this one follows every ancestor's transform and
        layout too, so its corners go straight to :meth:`View3D.project <svgwriter.scene3d.View3D.project>`.

        Returns
        -------
        tuple of (float, float, float), or None
            The lowest and the highest corner, or None when nothing visible is at or below the node.

        See Also
        --------
        world_point : A point on this box.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> table = scene3d.Group3D().translate(0, 1, 0)
        >>> top = table.add(scene3d.box(2, 0.1, 1)).translate(0, 0.05, 0)
        >>> top.bounds
        ((-1.0, 0.0, -0.5), (1.0, 0.1, 0.5))
        >>> top.world_bounds
        ((-1.0, 1.0, -0.5), (1.0, 1.1, 0.5))
        """
        parent = self.parent
        if parent is None:
            return self.bounds
        slot = parent._slot(self)
        base = np.asarray(parent.world_matrix)
        points = mesh_points(self, base if slot is None else base @ slot)
        if points is None:
            return None
        low, high = points.min(axis=0), points.max(axis=0)
        return (tuple(float(v) + 0.0 for v in low), tuple(float(v) + 0.0 for v in high))  # type: ignore[return-value]

    def world_point(self, x: Align | float = CENTER, y: Align | float = CENTER,
                    z: Align | float = CENTER) -> tuple[float, float, float]:
        """A point on the node's box in the world: its middle, the middle of its top, a corner...

        Parameters
        ----------
        x, y, z : {"start", "center", "end"} or float, optional
            Where along each axis of :attr:`world_bounds`: the low end (left, bottom, back), the middle or
            the high end (right, top, front), or a share of the size (0 at the low end, 1 at the high end,
            outside that range beyond it). Default to ``"center"``.

        Returns
        -------
        tuple of float
            The point in world coordinates; the node's :attr:`world_position` when it shows nothing.

        Raises
        ------
        ValueError
            If a place is not one of the names.

        See Also
        --------
        world_bounds : The box.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> world = scene3d.World()
        >>> house = world.add(scene3d.box(2, 1, 1)).translate(3, 0.5, 0)
        >>> house.world_point(y="end")
        (3.0, 1.0, 0.0)
        >>> house.world_point("start", 1.2, "end")
        (2.0, 1.2, 0.5)
        """
        box = self.world_bounds
        if box is None:
            return self.world_position
        low, high = box
        shares = [ALIGN_SHARE[_choice(place, axis)] if isinstance(place, str) else float(place)
                  for place, axis in zip((x, y, z), AXES, strict=True)]
        return tuple(a + share * (b - a) + 0.0 for a, b, share in zip(low, high, shares, strict=True))  # type: ignore[return-value]

    def _compose(self, op: Matrix3D, local: bool, pivot: bool = True) -> None:
        if local:
            self.t = self.t @ op
            return
        if pivot:
            x, y, z = self.position
            op = Matrix3D.translate(x, y, z) @ op @ Matrix3D.translate(-x, -y, -z)
        self.t = op @ self.t

    @chainable
    def translate(self, dx: float, dy: float = 0.0, dz: float = 0.0, *, local: bool = False) -> None:
        """Move by ``(dx, dy, dz)`` and return ``self``.

        Parameters
        ----------
        dx, dy, dz : float
            Offset in world units; *dy* and *dz* default to 0.
        local : bool, optional
            Measure along the node's own (turned, scaled) axes instead of its parent's. Defaults to False.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.Node().rotate_y(90).translate(1, 0, 0, local=True).position
        (0.0, 0.0, -1.0)
        """
        self._compose(Matrix3D.translate(dx, dy, dz), local, pivot=False)

    @chainable
    def rotate_x(self, degrees: AngleLike, *, local: bool = False) -> None:
        """Turn about the x axis through the node's origin and return ``self``.

        Positive angles turn y towards z (counter-clockwise looking from +x towards the origin).

        Parameters
        ----------
        degrees : float or Angle
            Angle (numbers are degrees).
        local : bool, optional
            Turn about the node's own x axis. Defaults to False.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> node = scene3d.Node().rotate_x(90)
        >>> [round(v) for v in node.t.values[:3]], [round(v) for v in node.t.values[8:11]]
        ([1, 0, 0], [0, 1, 0])
        """
        self._compose(Matrix3D.rotate_x(_degrees(degrees)), local)

    @chainable
    def rotate_y(self, degrees: AngleLike, *, local: bool = False) -> None:
        """Turn about the vertical (y) axis through the node's origin and return ``self``.

        Positive angles turn z towards x (counter-clockwise seen from above).

        Parameters
        ----------
        degrees : float or Angle
            Angle (numbers are degrees).
        local : bool, optional
            Turn about the node's own y axis. Defaults to False.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.Node().translate(1, 0, 0).rotate_y(90).position
        (1.0, 0.0, 0.0)
        """
        self._compose(Matrix3D.rotate_y(_degrees(degrees)), local)

    @chainable
    def rotate_z(self, degrees: AngleLike, *, local: bool = False) -> None:
        """Turn about the z axis through the node's origin and return ``self``.

        Positive angles turn x towards y (counter-clockwise seen from the front).

        Parameters
        ----------
        degrees : float or Angle
            Angle (numbers are degrees).
        local : bool, optional
            Turn about the node's own z axis. Defaults to False.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> [round(v) for v in scene3d.Node().rotate_z(90).t.values[:3]]
        [0, -1, 0]
        """
        self._compose(Matrix3D.rotate_z(_degrees(degrees)), local)

    @chainable
    def rotate3d(self, x: float, y: float, z: float, degrees: AngleLike, *, local: bool = False) -> None:
        """Turn about the axis ``(x, y, z)`` through the node's origin and return ``self``.

        Parameters
        ----------
        x, y, z : float
            Axis direction; its length does not matter.
        degrees : float or Angle
            Angle (numbers are degrees); counter-clockwise looking down the axis towards the origin.
        local : bool, optional
            Read the axis in the node's own frame. Defaults to False.

        Raises
        ------
        ValueError
            If the axis is ``(0, 0, 0)``.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> [round(v) for v in scene3d.Node().rotate3d(0, 1, 0, 90).t.values[:3]]
        [0, 0, 1]
        """
        self._compose(Matrix3D.rotate3d(x, y, z, _degrees(degrees)), local)

    @chainable
    def scale(self, sx: float, sy: float | None = None, sz: float | None = None, *, local: bool = False) -> None:
        """Scale about the node's origin and return ``self``.

        Parameters
        ----------
        sx : float
            Factor along x.
        sy, sz : float, optional
            Factors along y and z. Default to *sx*.
        local : bool, optional
            Scale along the node's own axes. Defaults to False.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.Node().scale(2).t.values[10]
        2.0
        """
        self._compose(Matrix3D.scale(sx, sx if sy is None else sy, sx if sz is None else sz), local)

    @chainable
    def apply(self, matrix: Matrix3D | ArrayLike, *, local: bool = False) -> None:
        """Compose *matrix* with the transform (after it, in the parent's frame) and return ``self``.

        Unlike the turns and scales, *matrix* is applied as is, about the parent's origin.

        Parameters
        ----------
        matrix : Matrix3D or array_like
            A :class:`~svgwriter.Matrix3D` or a ``(4, 4)`` array read row by row.
        local : bool, optional
            Compose before the transform, in the node's own frame. Defaults to False.

        Examples
        --------
        >>> import svgwriter as svg
        >>> from svgwriter import scene3d
        >>> scene3d.Node().apply(svg.Matrix3D.translate(0, 0, 4)).position
        (0.0, 0.0, 4.0)
        """
        self._compose(as_matrix_3d(matrix), local, pivot=False)

    @chainable
    def reset(self) -> None:
        """Clear the transform to the identity and return ``self``.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.Node().translate(1, 2, 3).reset().t.is_identity
        True
        """
        self.t = Matrix3D()

    @chainable
    def look_at(self, target: Point3DLike, *, up: Point3DLike = DEFAULT_UP) -> None:
        """Turn the node in place so its -z axis points at *target* and return ``self``.

        Cameras look down their -z axis, so this aims a camera. The node keeps its position and loses
        any scale.

        Parameters
        ----------
        target : (float, float, float)
            The point to face, in the parent's coordinates.
        up : (float, float, float), optional
            The direction the node's +y should lean towards. Defaults to y up.

        Raises
        ------
        ValueError
            If *target* is the node's own position.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> node = scene3d.Node().translate(0, 0, 5).look_at((0, 0, 0))
        >>> node.position, node.t.values[10]
        ((0.0, 0.0, 5.0), 1.0)
        """
        frame = frame_at(np.asarray(self.position), as_point_3d(target, "target"), as_point_3d(up, "up direction"))
        self.t = Matrix3D.from_array(frame)


class Group3D(Node):
    """A node that only holds other nodes, so they move, turn and hide together.

    Parameters
    ----------
    name : str, optional
        A name to find the group by. Defaults to None.
    visible : bool, optional
        Whether the group's nodes are drawn. Defaults to True.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> pair = scene3d.Group3D(name="pair")
    >>> _ = pair.add(scene3d.box()), pair.add(scene3d.sphere(radius=0.4)).translate(0, 1, 0)
    >>> len(pair), pair.rotate_y(30).name
    (2, 'pair')
    """


class World(Group3D):
    """The root of a 3D scene: every node to draw, and how the space around them looks.

    Draw it into a document through :class:`~svgwriter.scene3d.View3D` with a camera.

    Parameters
    ----------
    background : color, optional
        Paint behind everything in a view of this world. Defaults to None (transparent).
    ground : Ground or float, optional
        The level things stand on, which catches their shadows: a :class:`Ground`, or its height ``y``
        for one with planar shadows. Kept as :attr:`ground`; set it again at any time. Defaults to None,
        no shadows.
    name : str, optional
        A name for the world. Defaults to None.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> world = scene3d.World(background="white")
    >>> _ = world.add(scene3d.box())
    >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=20, distance=4)
    >>> len(scene3d.View3D(world, camera, width=120, height=90).faces)
    3

    A ground at ``y = 0`` that catches the box's shadow:

    >>> world.ground = 0
    >>> world.ground
    Ground(y=0.0, shadow='planar', opacity=0.3, blur=2.0, color='shadow')
    """

    def __init__(self, *, background: ColorLike | None = None, ground: Ground | float | None = None,
                 name: str | None = None) -> None:
        super().__init__(name=name)
        self.background = background
        self.ground = ground  # type: ignore[assignment]

    @property
    def ground(self) -> Ground | None:
        """The level that catches shadows, or None for no shadows; set a :class:`Ground` or a height.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> world = scene3d.World(ground=scene3d.Ground(-1, shadow="contact"))
        >>> world.ground.y, world.ground.shadow
        (-1.0, 'contact')
        """
        return self._ground

    @ground.setter
    def ground(self, value: Ground | float | None) -> None:
        self._ground = value if value is None or isinstance(value, Ground) else Ground(float(value))


@dataclass(frozen=True)
class Ground:
    """A level floor at height ``y`` that catches the shadows of what stands over it, for :attr:`World.ground`.

    The shadows are drawn in a view as one soft dark shape over the faces lying on the ground (a
    :func:`~svgwriter.scene3d.plane` floor at the same height) and under everything else; the ground
    itself is not drawn. The light is the view's: its ``light`` direction, or the key light that moves
    with the camera.

    Parameters
    ----------
    y : float, optional
        The ground's height. Defaults to 0.
    shadow : {"planar", "contact"} or None, optional
        ``"planar"`` casts each mesh's outline along the light onto the ground; ``"contact"`` puts a
        soft round spot under each object of the world (its direct children), darker the closer it
        stands; None casts nothing. Defaults to ``"planar"``.
    opacity : float, optional
        Darkness of the shadows, 0 to 1. Defaults to 0.3.
    blur : float, optional
        Softness: the standard deviation of the blur in user units of the view; 0 for sharp edges.
        Defaults to 2.
    color : color, optional
        Shadow color: any color or a palette name. Defaults to ``"shadow"``, the theme's shadow color.

    Raises
    ------
    ValueError
        If the shadow kind is unknown, the opacity is outside 0 to 1, or the blur is negative.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> world = scene3d.World(ground=scene3d.Ground(blur=0))
    >>> _ = world.add(scene3d.plane(4, 4))
    >>> _ = world.add(scene3d.box()).translate(0, 0.5, 0)
    >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=30, distance=6)
    >>> view = scene3d.View3D(world, camera, width=200, height=150)
    >>> view.shadow.tag, len(view.shadow), len(view.faces)
    ('g', 1, 4)
    """

    y: float = 0.0
    shadow: GroundShadow | None = "planar"
    opacity: float = SHADOW_OPACITY
    blur: float = SHADOW_BLUR
    color: ColorLike = "shadow"

    def __post_init__(self) -> None:
        object.__setattr__(self, "y", float(self.y))
        if self.shadow is not None:
            kind = str(self.shadow).replace("-", "_")
            if kind not in SHADOW_KINDS:
                raise ValueError(f"shadow is one of {', '.join(map(repr, SHADOW_KINDS))} or None, got {self.shadow!r}")
            object.__setattr__(self, "shadow", kind)
        if not 0 <= self.opacity <= 1:
            raise ValueError(f"opacity is between 0 and 1, got {self.opacity}")
        if not self.blur >= 0:
            raise ValueError(f"blur is 0 or more, got {self.blur}")
        object.__setattr__(self, "opacity", float(self.opacity))
        object.__setattr__(self, "blur", float(self.blur))


def placed(node: Node, matrix: np.ndarray) -> Iterator[tuple[Node, np.ndarray]]:
    """Every visible node at or below *node* with the matrix to the frame *matrix* maps *node*'s parent into.

    Hidden nodes hide their children; layouts add where they place each child.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.world import placed
    >>> group = scene3d.Group3D()
    >>> _ = group.add(scene3d.Node()).translate(1, 0, 0)
    >>> [matrix[0, 3].item() for _, matrix in placed(group, np.eye(4))]
    [0.0, 1.0]
    """
    if not node.visible:
        return
    matrix = matrix @ np.asarray(node.t)
    yield node, matrix
    slots = node._slots()
    for number, child in enumerate(node.children):
        yield from placed(child, matrix if slots is None else matrix @ slots[number])


def mesh_points(node: Node, matrix: np.ndarray) -> np.ndarray | None:
    """The corners of every visible mesh at or below *node*, mapped by *matrix* after *node*'s transform.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.world import mesh_points
    >>> mesh_points(scene3d.box(), np.eye(4)).shape
    (8, 3)
    """
    clouds = [transform_points(at, item.vertices) for item, at in placed(node, matrix)  # type: ignore[attr-defined]
              if hasattr(item, "vertices")]
    return np.concatenate(clouds) if clouds else None


def _choice(place: str, axis: str) -> str:
    if place not in ALIGNMENTS:
        raise ValueError(f"{axis} is one of {', '.join(map(repr, ALIGNMENTS))} or a number, got {place!r}")
    return place


def _degrees(value: AngleLike) -> float:
    return float(value) if isinstance(value, Real) else Angle.from_string(value).degrees


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
