"""
glTF 2.0, the open standard for 3D scenes: binary ``.glb`` and JSON ``.gltf`` files.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from ...._internal._presets import MESH_FORMATS
from ._base import MeshFormat
from ._constants import BINARY_PRIORITY, GLB_MAGIC, TEXT_PRIORITY
from ._gltf_read import read_gltf, split_glb
from ._gltf_write import gltf_document, join_glb

if TYPE_CHECKING:
    from collections.abc import Callable

    from ..world import Node

__all__ = ["Glb", "Gltf"]


@MESH_FORMATS.register(name="glb")
class Glb(MeshFormat):
    """Binary glTF (``.glb``): a whole scene in one file, which Office, web viewers and 3D tools open.

    Reading keeps the default scene's node tree with each node's name and transform, triangle meshes
    (strips and fans too; points and lines are skipped), vertex normals, vertex colors (as face colors,
    each face the mean of its corners, times the base color) and each material's base color as a
    :class:`~vecscript.scene3d.Lambert` (an unlit one as :class:`~vecscript.scene3d.Flat`), with its
    opacity when it blends and whether it is double-sided. Textures, cameras, lights, skins and animations
    are not read; a file that requires another extension (mesh compression, quantization) raises.

    Writing keeps the node tree with transforms, cuts faces into triangles and writes each material's color
    in linear light with no metal and full roughness, and the vecscript material itself, so reading the
    file back gives the same materials. Face colors become vertex colors over a white base.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> data = scene3d.box(name="crate").export("glb")
    >>> data[:4], scene3d.load(data).name
    (b'glTF', 'crate')
    """

    extensions = (".glb",)
    mime = "model/gltf-binary"
    priority = BINARY_PRIORITY

    def recognizes(self, data: bytes) -> bool:
        return data[:4] == GLB_MAGIC

    def read(self, data: bytes, *, files: Callable[[str], bytes] | None = None) -> Node:
        document, chunk = split_glb(data)
        return read_gltf(document, chunk, files)

    def write(self, node: Node, *, name: str | None = None, **options: Any) -> bytes:
        if options:
            raise TypeError(f"GLB takes no options, got {', '.join(options)}")
        return join_glb(*gltf_document(node, embed=False))


@MESH_FORMATS.register(name="gltf")
class Gltf(MeshFormat):
    """glTF JSON (``.gltf``): the scene as text, its binary data written inside it as a ``data:`` URI.

    Reading keeps the default scene's node tree with each node's name and transform, triangle meshes
    (strips and fans too; points and lines are skipped), vertex normals, vertex colors (as face colors,
    each face the mean of its corners, times the base color) and each material's base color as a
    :class:`~vecscript.scene3d.Lambert` (an unlit one as :class:`~vecscript.scene3d.Flat`), with its
    opacity when it blends and whether it is double-sided. Textures, cameras, lights, skins and animations
    are not read; a file that requires another extension (mesh compression, quantization) raises.

    Writing keeps the node tree with transforms, cuts faces into triangles and writes each material's color
    in linear light with no metal and full roughness, and the vecscript material itself, so reading the
    file back gives the same materials. Face colors become vertex colors over a white base.

    Buffers in files beside a ``.gltf`` are read when the model is loaded from its path.

    Examples
    --------
    >>> import json
    >>> from vecscript import scene3d
    >>> document = json.loads(scene3d.box().export("gltf"))
    >>> document["asset"]["version"], document["buffers"][0]["uri"][:5]
    ('2.0', 'data:')
    """

    extensions = (".gltf",)
    mime = "model/gltf+json"
    binary = False
    priority = TEXT_PRIORITY

    def recognizes(self, data: bytes) -> bool:
        head = data[:65536].lstrip()
        return head[:1] == b"{" and b'"asset"' in head

    def read(self, data: bytes, *, files: Callable[[str], bytes] | None = None) -> Node:
        try:
            document = json.loads(data.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError(f"the glTF file is not valid JSON: {error}") from None
        return read_gltf(document, None, files)

    def write(self, node: Node, *, name: str | None = None, **options: Any) -> bytes:
        if options:
            raise TypeError(f"glTF takes no options, got {', '.join(options)}")
        document, _ = gltf_document(node, embed=True)
        return json.dumps(document, indent=1).encode("utf-8")


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
