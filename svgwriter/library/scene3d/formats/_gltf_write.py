"""
Writing glTF 2.0: the node tree with transforms, triangle meshes in one binary buffer, materials as base
colors that also keep the svgwriter material.
"""

from __future__ import annotations

import base64
import json
import struct
from typing import TYPE_CHECKING, Any

import numpy as np

from ._constants import (
    GLB_BIN,
    GLB_JSON,
    GLB_MAGIC,
    GLB_VERSION,
    GLTF_ARRAY_BUFFER,
    GLTF_ELEMENT_BUFFER,
    GLTF_GENERATOR,
    GLTF_UNLIT,
    GLTF_VERSION,
)
from ._shared import srgb_to_linear, triangles

if TYPE_CHECKING:
    from ..materials import Material
    from ..mesh import Mesh
    from ..world import Node

__all__ = ["gltf_document", "join_glb"]

_FLOAT, _UINT16, _UINT32 = 5126, 5123, 5125


def gltf_document(node: Node, *, embed: bool) -> tuple[dict[str, Any], bytes]:
    """The glTF JSON document of *node* and its binary buffer; with *embed* the buffer is also a ``data:``
    URI inside the document (a ``.gltf`` file on its own), else it is the binary chunk of a ``.glb``.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> document, buffer = gltf_document(scene3d.box(name="crate"), embed=False)
    >>> document["nodes"], len(buffer)
    ([{'name': 'crate', 'mesh': 0}], 168)
    """
    builder = _Builder()
    root = builder.node(node, None)
    document: dict[str, Any] = {"asset": {"version": GLTF_VERSION, "generator": GLTF_GENERATOR}, "scene": 0,
                                "scenes": [{"nodes": [] if root is None else [root]}]}
    buffer = b"".join(builder.chunks)
    for key, values in (("nodes", builder.nodes), ("meshes", builder.meshes), ("materials", builder.materials),
                        ("accessors", builder.accessors), ("bufferViews", builder.views)):
        if values:
            document[key] = values
    if buffer:
        entry: dict[str, Any] = {"byteLength": len(buffer)}
        if embed:
            entry["uri"] = "data:application/octet-stream;base64," + base64.b64encode(buffer).decode("ascii")
        document["buffers"] = [entry]
    if builder.unlit:
        document["extensionsUsed"] = [GLTF_UNLIT]
    return document, buffer


def join_glb(document: dict[str, Any], buffer: bytes) -> bytes:
    """A binary glTF file of *document* and its binary chunk, each padded to 4 bytes.

    Examples
    --------
    >>> join_glb({"asset": {"version": "2.0"}}, b"")[:4]
    b'glTF'
    """
    text = json.dumps(document, separators=(",", ":")).encode("utf-8")
    text += b" " * (-len(text) % 4)
    chunks = struct.pack("<II", len(text), GLB_JSON) + text
    if buffer:
        padded = buffer + b"\x00" * (-len(buffer) % 4)
        chunks += struct.pack("<II", len(padded), GLB_BIN) + padded
    return GLB_MAGIC + struct.pack("<II", GLB_VERSION, 12 + len(chunks)) + chunks


class _Builder:
    def __init__(self) -> None:
        self.chunks: list[bytes] = []
        self.size = 0
        self.views: list[dict[str, Any]] = []
        self.accessors: list[dict[str, Any]] = []
        self.materials: list[dict[str, Any]] = []
        self.meshes: list[dict[str, Any]] = []
        self.nodes: list[dict[str, Any]] = []
        self.unlit = False
        self._made: dict[tuple[int, bool], int] = {}

    def accessor(self, values: np.ndarray, component: int, kind: str, target: int, *, bounds: bool = False) -> int:
        data = values.tobytes()
        self.views.append({"buffer": 0, "byteOffset": self.size, "byteLength": len(data), "target": target})
        padding = b"\x00" * (-len(data) % 4)
        self.chunks += [data, padding]
        self.size += len(data) + len(padding)
        entry: dict[str, Any] = {"bufferView": len(self.views) - 1, "componentType": component, "count": len(values),
                                 "type": kind}
        if bounds:
            entry["min"], entry["max"] = values.min(axis=0).tolist(), values.max(axis=0).tolist()
        self.accessors.append(entry)
        return len(self.accessors) - 1

    def material(self, material: Material, tinted: bool) -> int:
        from .._saved import material_data
        from ..materials import Flat

        key = (id(material), tinted)
        if key not in self._made:
            color = [1.0, 1.0, 1.0] if tinted else srgb_to_linear(np.asarray(material.rgb)).tolist()
            entry: dict[str, Any] = {"pbrMetallicRoughness": {"baseColorFactor": [*color, material.opacity],
                                                              "metallicFactor": 0.0, "roughnessFactor": 1.0}}
            if material.opacity < 1:
                entry["alphaMode"] = "BLEND"
            if material.double_sided:
                entry["doubleSided"] = True
            if isinstance(material, Flat):
                entry["extensions"] = {GLTF_UNLIT: {}}
                self.unlit = True
            try:
                saved = material_data(material)
            except TypeError:
                saved = None
            if saved is not None:
                entry["name"] = saved["kind"]
                entry["extras"] = {"svgwriter": saved}
            self.materials.append(entry)
            self._made[key] = len(self.materials) - 1
        return self._made[key]

    def mesh(self, mesh: Mesh) -> int | None:
        cut, owners = triangles(mesh)
        if not len(cut):
            return None
        points, normals = mesh.vertices, mesh.vertex_normals
        attributes: dict[str, int] = {}
        if mesh.face_colors is not None:
            points = points[cut].reshape(-1, 3)
            normals = None if normals is None else normals[cut].reshape(-1, 3)
            tint = np.repeat(srgb_to_linear(mesh.face_colors[owners]), 3, axis=0)
            cut = np.arange(len(points)).reshape(-1, 3)
            attributes["COLOR_0"] = self.accessor(tint.astype("<f4"), _FLOAT, "VEC3", GLTF_ARRAY_BUFFER)
        attributes["POSITION"] = self.accessor(points.astype("<f4"), _FLOAT, "VEC3", GLTF_ARRAY_BUFFER, bounds=True)
        if normals is not None:
            attributes["NORMAL"] = self.accessor(normals.astype("<f4"), _FLOAT, "VEC3", GLTF_ARRAY_BUFFER)
        small = len(points) <= np.iinfo(np.uint16).max
        indices = self.accessor(cut.reshape(-1, 1).astype("<u2" if small else "<u4"), _UINT16 if small else _UINT32,
                                "SCALAR", GLTF_ELEMENT_BUFFER)
        primitive = {"attributes": dict(sorted(attributes.items(), key=lambda pair: pair[1])), "indices": indices,
                     "material": self.material(mesh.material, mesh.face_colors is not None)}
        self.meshes.append({"primitives": [primitive]})
        return len(self.meshes) - 1

    def node(self, item: Node, slot: np.ndarray | None) -> int | None:
        from ..mesh import Mesh

        if not item.visible:
            return None
        matrix = np.asarray(item.t) if slot is None else slot @ np.asarray(item.t)
        entry: dict[str, Any] = {}
        if item.name:
            entry["name"] = item.name
        if not np.array_equal(matrix, np.eye(4)):
            entry["matrix"] = (matrix.T.ravel() + 0.0).tolist()
        if isinstance(item, Mesh):
            found = self.mesh(item)
            if found is not None:
                entry["mesh"] = found
        slots = item._slots()
        children = [self.node(child, None if slots is None else slots[number]) for number, child in enumerate(item.children)]
        if any(child is not None for child in children):
            entry["children"] = [child for child in children if child is not None]
        self.nodes.append(entry)
        return len(self.nodes) - 1


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
