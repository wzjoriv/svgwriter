"""
The 3D scene graph: :class:`Node` (a 4x4 transform with children), :class:`Group3D` and the root :class:`World`.

The world is right-handed with y up: x to the right, y up and z towards a viewer looking from the front.
Every node keeps its transform as :attr:`Node.t`, a :class:`~svgwriter.Matrix3D` mapping its own
coordinates into its parent's.
"""

from __future__ import annotations

from collections.abc import Iterator
from numbers import Real
from typing import TYPE_CHECKING, Any

import numpy as np

from ..._internal._pictured import Pictured
from ..._internal._registry import chainable
from ...model.transform.matrix3d import Matrix3D
from ...model.units import Angle
from ._constants import DEFAULT_UP
from ._math import as_matrix_3d, as_point_3d, frame_at

if TYPE_CHECKING:
    from ...types import AngleLike, ArrayLike, ColorLike, Point3DLike

__all__ = ["Group3D", "Node", "World"]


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

    def add(self, node: Node) -> Node:
        """Make *node* a child of this one (moving it from any other parent) and return *node*.

        Parameters
        ----------
        node : Node
            The child.

        Returns
        -------
        Node
            *node*, so calls can go on with it.

        Raises
        ------
        ValueError
            If *node* is this node or one of its ancestors.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> world = scene3d.World()
        >>> world.add(scene3d.sphere()).translate(0, 1, 0).position
        (0.0, 1.0, 0.0)
        """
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
        node = self.parent
        while node is not None:
            matrix = node.t @ matrix
            node = node.parent
        return matrix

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
    """

    def __init__(self, *, background: ColorLike | None = None, name: str | None = None) -> None:
        super().__init__(name=name)
        self.background = background


def _degrees(value: AngleLike) -> float:
    return float(value) if isinstance(value, Real) else Angle.from_string(value).degrees


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
