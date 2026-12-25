"""
Reading glTF 2.0: the JSON and binary containers, accessors, the node tree and base colors as materials.
"""

from __future__ import annotations

import base64
import json
import struct
from typing import TYPE_CHECKING, Any

import numpy as np

from ....model.transform.matrix3d import Matrix3D
from ._constants import (
    GLB_BIN,
    GLB_HEADER,
    GLB_JSON,
    GLB_MAGIC,
    GLB_VERSION,
    GLTF_COMPONENTS,
    GLTF_SIZES,
    GLTF_SUPPORTED_EXTENSIONS,
    GLTF_TRIANGLE_FAN,
    GLTF_TRIANGLE_STRIP,
    GLTF_TRIANGLES,
    GLTF_UNLIT,
)
from ._shared import color_material, linear_to_srgb, make_mesh, single

if TYPE_CHECKING:
    from collections.abc import Callable

    from ..materials import Material
    from ..world import Node

__all__ = ["read_gltf", "split_glb"]

_MAX_DEPTH = 256


def split_glb(data: bytes) -> tuple[dict[str, Any], bytes | None]:
    """The JSON document and the binary chunk (None when absent) of a binary glTF file.

    Raises
    ------
    ValueError
        If the header or the chunks are damaged.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> document, chunk = split_glb(scene3d.box().export("glb"))
    >>> document["asset"]["version"], len(chunk) > 0
    ('2.0', True)
    """
    if len(data) < GLB_HEADER or data[:4] != GLB_MAGIC:
        raise ValueError("a binary glTF file starts with 'glTF'")
    version, length = struct.unpack_from("<II", data, 4)
    if version != GLB_VERSION:
        raise ValueError(f"binary glTF version {version} is not supported (only {GLB_VERSION})")
    if length > len(data):
        raise ValueError(f"the binary glTF file is cut short: {len(data)} of {length} bytes")
    offset, document, chunk = GLB_HEADER, None, None
    while offset + 8 <= length:
        size, kind = struct.unpack_from("<II", data, offset)
        body = data[offset + 8:offset + 8 + size]
        if len(body) < size:
            raise ValueError("a binary glTF chunk is cut short")
        if kind == GLB_JSON and document is None:
            document = json.loads(body.decode("utf-8"))
        elif kind == GLB_BIN and chunk is None:
            chunk = body
        offset += 8 + size
    if document is None:
        raise ValueError("the binary glTF file has no JSON chunk")
    return document, chunk


def read_gltf(document: dict[str, Any], chunk: bytes | None, files: Callable[[str], bytes] | None) -> Node:
    """The nodes of the default scene of a glTF *document*, with *chunk* as its binary buffer.

    Raises
    ------
    ValueError
        If the version, a required extension or the data is not supported or damaged.
    """
    version = str(document.get("asset", {}).get("version", ""))
    if not version.startswith("2."):
        raise ValueError(f"only glTF 2.x files are read, got version {version!r}")
    missing = set(document.get("extensionsRequired", ())) - GLTF_SUPPORTED_EXTENSIONS
    if missing:
        raise ValueError(f"the glTF file needs extensions that are not supported: {', '.join(sorted(missing))}")
    reader = _Reader(document, chunk, files)
    scenes = document.get("scenes", [])
    if scenes:
        scene = scenes[int(document.get("scene", 0))]
        roots, title = scene.get("nodes", []), scene.get("name")
    else:
        below = {child for node in document.get("nodes", []) for child in node.get("children", [])}
        roots, title = [index for index in range(len(document.get("nodes", []))) if index not in below], None
    nodes = [reader.node(int(index), 0) for index in roots]
    if not nodes:
        raise ValueError("the glTF file has no nodes in its scene")
    return single(nodes, title if len(nodes) > 1 else None)


class _Reader:
    def __init__(self, document: dict[str, Any], chunk: bytes | None, files: Callable[[str], bytes] | None) -> None:
        self.document = document
        self.chunk = chunk
        self.files = files
        self.buffers: dict[int, bytes] = {}
        self.materials: dict[int, Material] = {}

    def buffer(self, index: int) -> bytes:
        if index not in self.buffers:
            entry = self.document["buffers"][index]
            uri = entry.get("uri")
            if uri is None:
                if self.chunk is None:
                    raise ValueError(f"glTF buffer {index} has no uri and the file no binary chunk")
                content = self.chunk
            elif uri.startswith("data:"):
                content = base64.b64decode(uri.split(",", 1)[1])
            elif self.files is None:
                raise ValueError(f"glTF buffer {index} is the file {uri!r}; load the model from its path")
            else:
                content = self.files(uri)
            if len(content) < int(entry.get("byteLength", 0)):
                raise ValueError(f"glTF buffer {index} is shorter than its byteLength")
            self.buffers[index] = content
        return self.buffers[index]

    def accessor(self, index: int) -> np.ndarray:
        """Accessor *index* as a float or integer array ``(count, components)``, normalized integers scaled."""
        entry = self.document["accessors"][index]
        kind = np.dtype(GLTF_COMPONENTS[int(entry["componentType"])])
        width, count = GLTF_SIZES[entry["type"]], int(entry["count"])
        if "bufferView" in entry:
            values = self.view(int(entry["bufferView"]), int(entry.get("byteOffset", 0)), kind, width, count).copy()
        else:
            values = np.zeros((count, width), dtype=kind)
        sparse = entry.get("sparse")
        if sparse:
            many = int(sparse["count"])
            where = sparse["indices"]
            spots = self.view(int(where["bufferView"]), int(where.get("byteOffset", 0)),
                              np.dtype(GLTF_COMPONENTS[int(where["componentType"])]), 1, many)[:, 0]
            given = sparse["values"]
            values[spots.astype(np.intp)] = self.view(int(given["bufferView"]), int(given.get("byteOffset", 0)), kind,
                                                      width, many)
        if entry.get("normalized") and kind.kind in "iu":
            top = float(np.iinfo(kind).max)
            return np.maximum(values.astype(float) / top, -1.0)
        return values

    def view(self, index: int, offset: int, kind: np.dtype, width: int, count: int) -> np.ndarray:
        entry = self.document["bufferViews"][index]
        content = self.buffer(int(entry["buffer"]))
        start = int(entry.get("byteOffset", 0)) + offset
        stride = int(entry.get("byteStride", 0)) or kind.itemsize * width
        end = start + stride * (count - 1) + kind.itemsize * width if count else start
        if end > int(entry.get("byteOffset", 0)) + int(entry["byteLength"]) or end > len(content):
            raise ValueError(f"glTF buffer view {index} is too short for its accessor")
        return np.ndarray((count, width), dtype=kind.newbyteorder("<"), buffer=content, offset=start,
                          strides=(stride, kind.itemsize))

    def node(self, index: int, depth: int) -> Node:
        from ..world import Group3D

        if depth > _MAX_DEPTH:
            raise ValueError("the glTF node tree is too deep (or loops)")
        entry = self.document["nodes"][index]
        made: Node
        if "mesh" in entry:
            mesh = self.document["meshes"][int(entry["mesh"])]
            parts = [part for number, primitive in enumerate(mesh.get("primitives", []))
                     if (part := self.primitive(primitive, None if number else entry.get("name") or mesh.get("name"))) is not None]
            if len(parts) == 1:
                made = parts[0]
            else:
                made = Group3D(name=entry.get("name") or mesh.get("name"))
                for part in parts:
                    part.name = None
                    made.add(part)
        else:
            made = Group3D(name=entry.get("name"))
        made.t = _matrix(entry)
        for child in entry.get("children", ()):
            made.add(self.node(int(child), depth + 1))
        return made

    def primitive(self, primitive: dict[str, Any], name: str | None) -> Node | None:
        mode = int(primitive.get("mode", GLTF_TRIANGLES))
        if mode not in (GLTF_TRIANGLES, GLTF_TRIANGLE_STRIP, GLTF_TRIANGLE_FAN):
            return None
        attributes = primitive["attributes"]
        points = self.accessor(int(attributes["POSITION"])).astype(float)
        order = (self.accessor(int(primitive["indices"]))[:, 0].astype(np.intp) if "indices" in primitive
                 else np.arange(len(points)))
        faces = _faces(order, mode)
        if not len(faces):
            return None
        normals = self.accessor(int(attributes["NORMAL"])).astype(float) if "NORMAL" in attributes else None
        material, base = self.material(primitive.get("material"))
        colors = None
        if "COLOR_0" in attributes:
            linear = self.accessor(int(attributes["COLOR_0"])).astype(float)[:, :3] * base
            colors = linear_to_srgb(np.array([linear[face].mean(axis=0) for face in faces]))
        return make_mesh(points, faces, name=name, material=material, face_colors=colors, normals=normals)

    def material(self, index: int | None) -> tuple[Material, np.ndarray]:
        """The material *index* names (a white one for None) and its base color in linear light."""
        if index is None:
            return color_material((1.0, 1.0, 1.0)), np.ones(3)
        entry = self.document["materials"][int(index)]
        factor = np.asarray(entry.get("pbrMetallicRoughness", {}).get("baseColorFactor", [1, 1, 1, 1]), dtype=float)
        if int(index) not in self.materials:
            self.materials[int(index)] = _saved_material(entry) or color_material(
                linear_to_srgb(factor[:3]), float(factor[3]) if entry.get("alphaMode") == "BLEND" else 1.0,
                double_sided=bool(entry.get("doubleSided", False)), flat=GLTF_UNLIT in entry.get("extensions", {}))
        return self.materials[int(index)], factor[:3]


def _saved_material(entry: dict[str, Any]) -> Material | None:
    """The vecscript material a glTF material keeps in its extras, when it is there and still readable."""
    from .._saved import read_material

    saved = entry.get("extras", {}).get("vecscript") if isinstance(entry.get("extras"), dict) else None
    if not isinstance(saved, dict):
        return None
    try:
        return read_material(saved)
    except (KeyError, TypeError, ValueError):
        return None


def _faces(order: np.ndarray, mode: int) -> np.ndarray:
    """Triangle vertex indices ``(T, 3)`` from a primitive's index list, without degenerate triangles."""
    if mode == GLTF_TRIANGLES:
        faces = order[:len(order) // 3 * 3].reshape(-1, 3)
    elif mode == GLTF_TRIANGLE_STRIP:
        steps = np.arange(max(len(order) - 2, 0))
        faces = np.stack([order[steps], order[steps + 1 + steps % 2], order[steps + 2 - steps % 2]], axis=-1)
    else:
        steps = np.arange(1, max(len(order) - 1, 1))
        faces = np.stack([np.full(len(steps), order[0]), order[steps], order[steps + 1]], axis=-1)
    keep = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
    return faces[keep]


def _matrix(entry: dict[str, Any]) -> Matrix3D:
    """A glTF node's transform: its column-major ``matrix``, else translation @ rotation @ scale."""
    if "matrix" in entry:
        return Matrix3D.from_array(np.asarray(entry["matrix"], dtype=float).reshape(4, 4).T)
    x, y, z, w = (float(value) for value in entry.get("rotation", (0, 0, 0, 1)))
    turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    grid = np.eye(4)
    grid[:3, :3] = turn * np.asarray(entry.get("scale", (1, 1, 1)), dtype=float)[None, :]
    grid[:3, 3] = np.asarray(entry.get("translation", (0, 0, 0)), dtype=float)
    return Matrix3D.from_array(np.round(grid, 15) + 0.0)


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
