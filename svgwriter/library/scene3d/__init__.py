"""
3D: worlds of meshes seen through a camera, drawn as real vector SVG (the ``[3d]`` extra).

A :class:`World` holds nodes (meshes, groups) placed with 4x4 transforms; a :class:`View3D` renders it
from a camera into a group of paths, one per visible face, that places and exports like any element.
The world is right-handed with y up; the flip to the page's y down happens inside the view.

Classes
-------
World, Group3D, Node
    The scene graph: the root, a holder of nodes, and what every node shares (transform, children).
Ground
    The level a world stands on, which catches shadows (``World(ground=)``).
Label3D
    Flat text in the world, facing the camera.
Mesh
    Vertices and polygon faces painted with a material.
PerspectiveCamera, OrthographicCamera, Camera
    Where a view looks from; ``orbit`` and ``look_at`` aim them.
Flat, Lambert, Material
    How faces are painted: one color, or matte under the key light. Ready finishes (``clay``, ``plastic``,
    ``paper``, ``chalk``, ``rubber``, ``slate``, ``glass``, ``ghost``, ``silhouette``) and the catalog
    (``list()``, ``get(name)``, ``swatches()``) are in ``scene3d.materials``.
View3D
    The rendered element: paths per face (``renderer="vector"``) or one picture (``renderer="raster"``),
    with optional edge lines (``edges=``) and ``silhouette()``. It draws when first written, measured or
    shown, and again after its world, camera or materials change.
Stack3D, Grid3D, Arc3D, Layout3D
    Groups that place their children from their boxes: a line, rows and columns, a fan or a circle.
BBox3D, Point3D
    A node's box (``node.bbox``, ``node.world_bbox``) with its 27 named points, and a point in space.
MeshFormat, MeshSource
    A 3D model file format (also ``svg.registry.mesh_format``), and the file a node was read from.

Functions
---------
box, sphere, plane, surface, prism, extrude, text, cylinder, cone, pyramid, torus, capsule, arrow
    Mesh primitives (also ``svg.registry.shape3d``): centered on the origin, an outline or words pushed
    along z, or an arrow from one point to another.
distribute
    Spread nodes along an axis with even gaps.
load
    Read a 3D model file (glTF, GLB, OBJ, STL, PLY, OFF); ``node.save(path)`` writes one.

Modules
-------
materials, renderers
    The catalogs of materials and of renderers (``svg.registry.material``, ``svg.registry.renderer3d``).

Notes
-----
Nothing here is imported until first used. With the vector renderer, after back-face culling, faces are cut to the camera's view
and painted back to front; by default the order is exact (faces are split along each other's planes
where needed), and ``View3D(visibility="sort")`` paints by farthest corner instead.

Examples
--------
>>> import svgwriter as svg
>>> from svgwriter import scene3d
>>> world = scene3d.World()
>>> _ = world.add(scene3d.plane(4, 4))
>>> _ = world.add(scene3d.box(material=scene3d.Lambert("tomato"))).translate(0, 0.5, 0)
>>> camera = scene3d.PerspectiveCamera(fov=40).orbit(azimuth=35, elevation=25, distance=6)
>>> doc = svg.Document(320, 240)
>>> view = doc.add(scene3d.View3D(world, camera, width=320, height=240))
>>> len(view.faces)
4
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ._placement import distribute
    from .bbox import BBox3D, Point3D
    from .camera import Camera, OrthographicCamera, PerspectiveCamera
    from .formats import MeshFormat, MeshSource, load
    from .ground import Ground
    from .label import Label3D
    from .layout import Arc3D, Grid3D, Layout3D, Stack3D
    from .materials import Flat, Lambert, Material
    from .mesh import Mesh
    from .mesh.primitives import (
        arrow,
        box,
        capsule,
        cone,
        cylinder,
        extrude,
        plane,
        prism,
        pyramid,
        sphere,
        surface,
        text,
        torus,
    )
    from .view import View3D
    from .world import Group3D, Node, World

__all__ = ["Arc3D", "BBox3D", "Camera", "Flat", "Grid3D", "Ground", "Group3D", "Label3D", "Lambert", "Layout3D", "Material", "Mesh",
           "MeshFormat", "MeshSource", "Node",
           "OrthographicCamera", "PerspectiveCamera", "Point3D", "Stack3D", "View3D", "World", "arrow", "box", "capsule", "cone", "cylinder",
           "distribute", "extrude", "load", "plane", "prism", "pyramid", "sphere", "surface", "text", "torus"]

_LAZY = {
    "Camera": "camera", "OrthographicCamera": "camera", "PerspectiveCamera": "camera",
    "Flat": "materials", "Lambert": "materials", "Material": "materials",
    "MeshFormat": "formats", "MeshSource": "formats", "load": "formats",
    "Mesh": "mesh", "arrow": "mesh.primitives", "box": "mesh.primitives", "extrude": "mesh.primitives", "plane": "mesh.primitives",
    "prism": "mesh.primitives", "sphere": "mesh.primitives", "surface": "mesh.primitives", "text": "mesh.primitives",
    "capsule": "mesh.primitives", "cone": "mesh.primitives", "cylinder": "mesh.primitives", "pyramid": "mesh.primitives",
    "torus": "mesh.primitives",
    "Arc3D": "layout", "Grid3D": "layout", "Layout3D": "layout", "Stack3D": "layout",
    "BBox3D": "bbox", "Point3D": "bbox", "distribute": "_placement",
    "View3D": "view", "Ground": "ground", "Group3D": "world", "Node": "world", "World": "world", "Label3D": "label",
}


def __getattr__(name: str) -> Any:
    """Import the 3D modules on first use."""
    if name in _LAZY:
        import importlib

        value = getattr(importlib.import_module(f".{_LAZY[name]}", __name__), name)
        globals()[name] = value
        return value
    if name in ("formats", "materials", "renderers"):
        import importlib

        return importlib.import_module(f".{name}", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted([*__all__, "formats", "materials", "renderers"])
