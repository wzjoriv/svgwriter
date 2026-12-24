"""
3D model files: read them with :func:`~svgwriter.scene3d.load`, write any node with ``node.save(path)``.

Built in: ``glb`` and ``gltf`` (glTF 2.0), ``obj`` (Wavefront, colors in a ``.mtl``), ``stl``, ``ply`` (all read
and written) and ``off`` (read). Add a format by subclassing :class:`MeshFormat` and registering it with
``@svg.registry.mesh_format(name=...)``. The module is their catalog too: ``list()``, ``get(name)`` and
``swatches()``.

Examples
--------
>>> from svgwriter import scene3d
>>> scene3d.formats.list()
['glb', 'gltf', 'obj', 'off', 'ply', 'stl']
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ...._internal._presets import MESH_FORMATS
from ...._internal._presets import browsing as _browsing
from ._base import MeshFormat, MeshSource, load
from ._gltf import Glb, Gltf
from ._obj import Obj
from ._off import Off
from ._ply import Ply
from ._stl import Stl

if TYPE_CHECKING:
    from collections.abc import Callable

__all__ = ["Glb", "Gltf", "MeshFormat", "MeshSource", "Obj", "Off", "Ply", "Stl", "get", "list", "load", "swatches"]

get: Callable[[str], type[MeshFormat]]
list, get, swatches = _browsing(MESH_FORMATS, __name__, "scene3d.formats")  # noqa: A001


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
