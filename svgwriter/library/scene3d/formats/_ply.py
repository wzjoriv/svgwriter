"""
PLY: one mesh of polygon faces with vertex or face colors and normals, as text or binary.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np

from ...._internal._presets import MESH_FORMATS
from ._base import MeshFormat
from ._constants import BINARY_PRIORITY, PLY_TYPES
from ._shared import make_mesh, merged

if TYPE_CHECKING:
    from collections.abc import Callable

    from ..world import Node

__all__ = ["Ply"]

_ORDERS = {"ascii": "<", "binary_little_endian": "<", "binary_big_endian": ">"}
_INDEX_NAMES = ("vertex_indices", "vertex_index")


@MESH_FORMATS.register(name="ply")
class Ply(MeshFormat):
    """PLY (``.ply``): one mesh of polygon faces with colors and normals, from scanners and research tools.

    Reading keeps vertex positions, normals and colors (vertex colors become face colors, each face the
    mean of its corners) and face colors; other elements are skipped. Writing makes little-endian binary
    files unless ``ascii=True``, with double-precision positions, polygon faces as they are, normals when
    every mesh has them and 8-bit face colors when the parts differ in color.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> data = scene3d.box().export("ply", ascii=True)
    >>> data.splitlines()[:3]
    [b'ply', b'format ascii 1.0', b'comment made by svgwriter']
    >>> scene3d.load(data).face_sizes.tolist()
    [4, 4, 4, 4, 4, 4]
    """

    extensions = (".ply",)
    mime = "application/x-ply"
    priority = BINARY_PRIORITY

    def recognizes(self, data: bytes) -> bool:
        return data[:4] in (b"ply\n", b"ply\r")

    def read(self, data: bytes, *, files: Callable[[str], bytes] | None = None) -> Node:
        elements, encoding, body = _header(data)
        order = _ORDERS[encoding]
        values: dict[str, dict[str, Any]] = {}
        if encoding == "ascii":
            tokens = body.split()
            position = 0
            for element in elements:
                values[element.name], position = _ascii_element(element, tokens, position)
        else:
            offset = 0
            for element in elements:
                values[element.name], offset = _binary_element(element, body, offset, order)
        vertex = values.get("vertex", {})
        if not {"x", "y", "z"} <= set(vertex):
            raise ValueError("a PLY file has a vertex element with x, y and z")
        points = np.column_stack([vertex[axis] for axis in "xyz"]).astype(float)
        face = values.get("face", {})
        faces = next((face[key] for key in _INDEX_NAMES if key in face), None)
        if faces is None:
            raise ValueError("a PLY mesh has a face element with a vertex_indices list")
        kinds = {element.name: {name: value for name, value, _ in element.properties} for element in elements}
        return make_mesh(points, faces, vertex_colors=_colors(vertex, kinds.get("vertex", {})),
                         face_colors=_colors(face, kinds.get("face", {})),
                         normals=np.column_stack([vertex[key] for key in ("nx", "ny", "nz")]).astype(float)
                         if {"nx", "ny", "nz"} <= set(vertex) else None)

    def write(self, node: Node, *, name: str | None = None, ascii: bool = False, **options: Any) -> bytes:  # noqa: A002
        if options:
            raise TypeError(f"PLY takes the option ascii= only, got {', '.join(options)}")
        found = merged(node)
        widest = max((len(face) for face in found.faces), default=3)
        count_type = "uchar" if widest < 256 else "uint"
        lines = ["ply", f"format {'ascii' if ascii else 'binary_little_endian'} 1.0", "comment made by svgwriter",
                 f"element vertex {len(found.vertices)}", "property double x", "property double y", "property double z"]
        if found.normals is not None:
            lines += ["property float nx", "property float ny", "property float nz"]
        lines += [f"element face {len(found.faces)}", f"property list {count_type} int vertex_indices"]
        if found.colors is not None:
            lines += ["property uchar red", "property uchar green", "property uchar blue"]
        lines.append("end_header")
        head = ("\n".join(lines) + "\n").encode("ascii")
        colors = None if found.colors is None else np.round(found.colors * 255).astype(np.uint8)
        if ascii:
            rows = [" ".join(repr(float(value)) for value in point) for point in found.vertices.tolist()]
            if found.normals is not None:
                rows = [f"{row} {' '.join(repr(float(value)) for value in normal)}"
                        for row, normal in zip(rows, found.normals.astype(np.float32).tolist(), strict=True)]
            for number, corners in enumerate(found.faces):
                tail = "" if colors is None else " " + " ".join(map(str, colors[number].tolist()))
                rows.append(f"{len(corners)} {' '.join(map(str, corners.tolist()))}{tail}")
            return head + ("\n".join(rows) + "\n").encode("ascii")
        fields = [("position", "<f8", 3)] + ([("normal", "<f4", 3)] if found.normals is not None else [])
        points = np.zeros(len(found.vertices), dtype=fields)
        points["position"] = found.vertices
        if found.normals is not None:
            points["normal"] = found.normals
        count_kind = "<u1" if count_type == "uchar" else "<u4"
        chunks = [head, points.tobytes()]
        for number, corners in enumerate(found.faces):
            chunks.append(np.array([len(corners)], dtype=count_kind).tobytes() + corners.astype("<i4").tobytes())
            if colors is not None:
                chunks.append(colors[number].tobytes())
        return b"".join(chunks)


@dataclass(frozen=True)
class _Element:
    name: str
    count: int
    properties: list[tuple[str, str, str | None]]
    """Each property's name, value type and, for a list, its count type."""


def _header(data: bytes) -> tuple[list[_Element], str, bytes]:
    end = data.find(b"end_header")
    if not data.startswith(b"ply") or end < 0:
        raise ValueError("a PLY file starts with 'ply' and has a header ending in 'end_header'")
    stop = data.index(b"\n", end) + 1
    elements: list[_Element] = []
    encoding = None
    for raw in data[:end].decode("ascii", "replace").splitlines()[1:]:
        words = raw.split()
        if not words or words[0] in ("comment", "obj_info"):
            continue
        if words[0] == "format":
            encoding = words[1] if len(words) > 1 else None
        elif words[0] == "element":
            elements.append(_Element(words[1], int(words[2]), []))
        elif words[0] == "property" and elements:
            if words[1] == "list":
                elements[-1].properties.append((words[4], _kind(words[3]), _kind(words[2])))
            else:
                elements[-1].properties.append((words[2], _kind(words[1]), None))
    if encoding not in _ORDERS:
        raise ValueError(f"a PLY format is ascii, binary_little_endian or binary_big_endian, got {encoding!r}")
    return elements, encoding, data[stop:]


def _kind(name: str) -> str:
    if name not in PLY_TYPES:
        raise ValueError(f"unknown PLY property type {name!r}")
    return PLY_TYPES[name]


def _ascii_element(element: _Element, tokens: list[bytes], position: int) -> tuple[dict[str, Any], int]:
    if all(count is None for _, _, count in element.properties):
        width = len(element.properties)
        table = np.array(tokens[position:position + width * element.count], dtype=float).reshape(element.count, width)
        return {name: table[:, column] for column, (name, _, _) in enumerate(element.properties)}, position + width * element.count
    found: dict[str, Any] = {name: [] for name, _, _ in element.properties}
    for _ in range(element.count):
        for name, _, count in element.properties:
            if count is None:
                found[name].append(float(tokens[position]))
                position += 1
            else:
                size = int(tokens[position])
                found[name].append([int(token) for token in tokens[position + 1:position + 1 + size]])
                position += 1 + size
    return {name: value if isinstance(value[0] if value else None, list) else np.array(value) for name, value in found.items()}, position


def _binary_element(element: _Element, body: bytes, offset: int, order: str) -> tuple[dict[str, Any], int]:
    if all(count is None for _, _, count in element.properties):
        kind = np.dtype([(name, order + value) for name, value, _ in element.properties])
        table = np.frombuffer(body, dtype=kind, count=element.count, offset=offset)
        return {name: table[name] for name, _, _ in element.properties}, offset + kind.itemsize * element.count
    fixed = _fixed_lists(element, body, offset, order)
    if fixed is not None:
        return fixed
    found: dict[str, list[Any]] = {name: [] for name, _, _ in element.properties}
    for _ in range(element.count):
        for name, value, count in element.properties:
            if count is None:
                item = np.frombuffer(body, dtype=order + value, count=1, offset=offset)
                found[name].append(item[0])
                offset += item.itemsize
            else:
                size = int(np.frombuffer(body, dtype=order + count, count=1, offset=offset)[0])
                offset += np.dtype(count).itemsize
                found[name].append(np.frombuffer(body, dtype=order + value, count=size, offset=offset).tolist())
                offset += np.dtype(value).itemsize * size
    return {name: np.array(items) if items and not isinstance(items[0], list) else items
            for name, items in found.items()}, offset


def _fixed_lists(element: _Element, body: bytes, offset: int, order: str) -> tuple[dict[str, Any], int] | None:
    """The element read at once when each of its lists has the length of the first record's, else None."""
    fields: list[tuple[str, str] | tuple[str, str, int]] = []
    position = offset
    for name, value, count in element.properties:
        if count is None:
            fields.append((name, order + value))
            position += np.dtype(value).itemsize
        else:
            size = int(np.frombuffer(body, dtype=order + count, count=1, offset=position)[0])
            fields += [(f"{name}.count", order + count), (name, order + value, size)]
            position += np.dtype(count).itemsize + np.dtype(value).itemsize * size
    kind = np.dtype(fields)  # type: ignore[arg-type]
    if offset + kind.itemsize * element.count > len(body):
        return None
    table = np.frombuffer(body, dtype=kind, count=element.count, offset=offset)
    for name, _, count in element.properties:
        if count is not None and (table[f"{name}.count"] != table[name].shape[-1]).any():
            return None
    return {name: table[name] for name, _, _ in element.properties}, offset + kind.itemsize * element.count


def _colors(values: dict[str, Any], kinds: dict[str, str]) -> np.ndarray | None:
    """Red, green and blue from 0 to 1: integer channels over their type's top value, floats as they are."""
    if not {"red", "green", "blue"} <= set(values):
        return None
    rgb = np.column_stack([np.asarray(values[key], dtype=float) for key in ("red", "green", "blue")])
    kind = np.dtype(kinds["red"])
    return rgb / float(np.iinfo(kind).max) if kind.kind in "iu" else rgb


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
