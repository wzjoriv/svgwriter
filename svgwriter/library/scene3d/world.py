"""
The 3D scene graph: :class:`Node` (a 4x4 transform with children), :class:`Group3D` and the root :class:`World`.

The world is right-handed with y up: x to the right, y up and z towards a viewer looking from the front.
Every node keeps its transform as :attr:`Node.t`, a :class:`~svgwriter.Matrix3D` mapping its own
coordinates into its parent's.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator
from typing import TYPE_CHECKING, Any, Final, TypeVar, overload

import numpy as np

from ..._internal._pictured import Pictured
from ...model.transform.matrix3d import Matrix3D
from ._changes import changed
from ._constants import UNTRACKED_FIELDS
from ._math import transform_points
from ._moves import NodeMoves
from ._placement import NodePlacement
from .bbox import BBox3D, Point3D
from .ground import Ground

if TYPE_CHECKING:
    from pathlib import Path

    from ...types import ColorLike, PathLike
    from .formats import MeshSource

__all__ = ["Group3D", "Node", "World", "mesh_points", "placed"]

N = TypeVar("N", bound="Node")


class Node(NodeMoves, NodePlacement, Pictured):
    """Anything placed in a 3D world: a transform :attr:`t` relative to its parent, and children.

    The transform and placement methods change the node in place and return it, like those of 2D elements:
    ``translate``, ``rotate_x``/``y``/``z``, ``rotate3d``, ``scale``, ``flip_x``/``y``/``z``, ``apply``,
    ``reset``, ``look_at``, ``place``, ``align``, ``right_of``, ``left_of``, ``above``, ``below``,
    ``in_front_of`` and ``behind``. Turns, scales and mirrors pivot on the node's own origin
    (:attr:`position`), so a moved box spins where it stands, or on ``about=``: a point name of its
    :attr:`bbox` or a point.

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
    Point3D(x=1.0, y=2.0, z=3.0)
    """

    def __init__(self, *, name: str | None = None, visible: bool = True) -> None:
        self.name = name
        self.visible = visible
        self.t: Matrix3D = Matrix3D()
        self.parent: Node | None = None
        self.children: list[Node] = []
        self._source: tuple[MeshSource, tuple[Any, ...]] | None = None

    def __setattr__(self, name: str, value: Any) -> None:
        object.__setattr__(self, name, value)
        if name not in UNTRACKED_FIELDS:
            changed(self)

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
        Point3D(x=0.0, y=1.0, z=0.0)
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
        changed(self)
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
        changed(self)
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
    def bbox(self) -> BBox3D:
        """The smallest box around the node's visible meshes, in its parent's coordinates.

        The box includes the node's transform and, inside a layout such as :class:`~svgwriter.scene3d.Stack3D`,
        where the layout places it. Its 27 named points (``top_center``, ``bottom_left_front``...) are where
        to put things relative to the node.

        Returns
        -------
        BBox3D
            The box; :attr:`BBox3D.empty` at the node's origin when nothing visible is at or below it.

        See Also
        --------
        world_bbox : The box in world coordinates.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> crate = scene3d.box(2, 1, 1).translate(0, 0.5, 0)
        >>> crate.bbox
        BBox3D(x=-1.0, y=0.0, z=-0.5, width=2.0, height=1.0, depth=1.0)
        >>> crate.bbox.top_center
        Point3D(x=0.0, y=1.0, z=0.0)
        >>> scene3d.Group3D().translate(1, 0, 0).bbox
        BBox3D.empty_at(1.0, 0.0, 0.0)
        """
        slot = None if self.parent is None else self.parent._slot(self)
        placed = np.eye(4) if slot is None else slot
        return _box(mesh_points(self, placed), placed @ np.asarray(self.t))

    @property
    def world_bbox(self) -> BBox3D:
        """The smallest box around the node's visible meshes, in world coordinates.

        :attr:`bbox` is in the parent's coordinates; this one follows every ancestor's transform and
        layout too, so its points go straight to :meth:`View3D.project <svgwriter.scene3d.View3D.project>`.

        Returns
        -------
        BBox3D
            The box; :attr:`BBox3D.empty` at the node's origin when nothing visible is at or below it.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> table = scene3d.Group3D().translate(0, 1, 0)
        >>> top = table.add(scene3d.box(2, 0.1, 1)).translate(0, 0.05, 0)
        >>> top.bbox.top, top.world_bbox.top
        (0.1, 1.1)
        >>> top.world_bbox.top_center
        Point3D(x=0.0, y=1.1, z=0.0)
        """
        parent = self.parent
        if parent is None:
            return self.bbox
        slot = parent._slot(self)
        base = np.asarray(parent.world_matrix)
        placed = base if slot is None else base @ slot
        return _box(mesh_points(self, placed), placed @ np.asarray(self.t))

    def _local_bbox(self) -> BBox3D:
        """The box in the node's own coordinates, before its transform."""
        return _box(mesh_points(self, np.linalg.inv(np.asarray(self.t))), np.eye(4))

    def clone(self: N) -> N:
        """A copy of the node and everything below it, with no parent.

        The copy shares the read-only vertex and face arrays of meshes, the materials and the model file it was
        read from, so clones are cheap; transforms, names and children are its own. ``copy.deepcopy(node)``
        does the same.

        Returns
        -------
        Node
            The copy, detached: add it anywhere.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> world = scene3d.World()
        >>> post = world.add(scene3d.box(0.2, 1, 0.2, name="post"))
        >>> fence = [world.add(post.clone()).translate(step, 0, 0) for step in (1, 2, 3)]
        >>> len(world), fence[0].parent is world, fence[0].vertices is post.vertices
        (4, True, True)
        """
        return copy.deepcopy(self)

    def __deepcopy__(self, memo: dict[int, Any]) -> Node:
        if id(self.parent) not in memo:
            memo[id(self.parent)] = None
        for value in vars(self).values():
            if isinstance(value, np.ndarray) and not value.flags.writeable:
                memo.setdefault(id(value), value)
        material = vars(self).get("material")
        if material is not None:
            memo.setdefault(id(material), material)
        source = vars(self).get("_source")
        if source is not None:
            memo.setdefault(id(source), source)
        twin = type(self).__new__(type(self))
        memo[id(self)] = twin
        for key, value in vars(self).items():
            twin.__dict__[key] = copy.deepcopy(value, memo)
        return twin

    def __getattr__(self, name: str) -> Any:
        if name in _RENAMED:
            raise AttributeError(f"{type(self).__name__}.{name} is gone; use {_RENAMED[name]}", name=name, obj=self)
        raise AttributeError(f"{type(self).__name__!r} object has no attribute {name!r}", name=name, obj=self)

    def _slots(self) -> list[np.ndarray] | None:
        """Where this node places each child on top of the child's own transform, or None to leave them be."""
        return None

    def _slot(self, child: Node) -> np.ndarray | None:
        slots = self._slots()
        if slots is None:
            return None
        return next(slot for each, slot in zip(self.children, slots, strict=True) if each is child)

    @property
    def position(self) -> Point3D:
        """Where the node's origin sits in its parent's coordinates.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.Node().translate(2, 0, -1).position
        Point3D(x=2.0, y=0.0, z=-1.0)
        """
        values = self.t.values
        return Point3D(values[3] + 0.0, values[7] + 0.0, values[11] + 0.0)

    @property
    def world_position(self) -> Point3D:
        """Where the node's origin sits in the world, after every ancestor's transform and layout.

        See Also
        --------
        position : The same point in the parent's coordinates.
        world_bbox : The node's box in the world.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> outer = scene3d.Group3D().translate(1, 0, 0)
        >>> outer.add(scene3d.Node().translate(0, 2, 0)).world_position
        Point3D(x=1.0, y=2.0, z=0.0)
        """
        values = self.world_matrix.values
        return Point3D(values[3] + 0.0, values[7] + 0.0, values[11] + 0.0)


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
    >>> view3_d = scene3d.View3D(world, camera, width=120, height=90)
    >>> len(view3_d.faces)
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
        self._ground = value if value is None or isinstance(value, Ground) else Ground(value)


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


def _box(points: np.ndarray | None, origin: np.ndarray) -> BBox3D:
    """The box around *points*; without points, the empty box where *origin* (a 4x4 matrix) puts the node's origin."""
    if points is None:
        return BBox3D.empty_at(*(float(v) for v in origin[:3, 3] / origin[3, 3]))
    return BBox3D.from_corners(points.min(axis=0), points.max(axis=0))


_RENAMED: Final = {"bounds": "bbox (a BBox3D)", "world_bounds": "world_bbox (a BBox3D)",
                   "world_point": "world_bbox.point(x, y, z) or a named point such as world_bbox.top_center"}


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
