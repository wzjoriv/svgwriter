"""
STL: triangles only, as text or binary; binary files may keep a 15-bit color per triangle.
"""

from __future__ import annotations

import re
import struct
from typing import TYPE_CHECKING, Any

import numpy as np

from ...._internal._presets import MESH_FORMATS
from .._math import face_normals, unit
from ._base import MeshFormat
from ._constants import STL_COLOR_BITS, STL_COLOR_MAGIC, STL_HEADER, STL_RECORD, TEXT_PRIORITY
from ._shared import make_mesh, merged

if TYPE_CHECKING:
    from collections.abc import Callable

    from ..world import Node

__all__ = ["Stl"]

_RECORD = np.dtype([("normal", "<f4", 3), ("corners", "<f4", (3, 3)), ("attribute", "<u2")])
_VERTEX = re.compile(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)")


@MESH_FORMATS.register(name="stl")
class Stl(MeshFormat):
    """STL (``.stl``): triangles for 3D printing and CAD, as text or binary.

    Reading welds corners at the same place into shared vertices and keeps triangle colors of binary
    files (either way of packing them). Writing makes binary files unless ``ascii=True``; meshes are
    merged into one, cut into triangles, and colors (when the parts differ in color) go into each
    triangle's attribute bytes at 5 bits a channel.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> data = scene3d.box().export("stl")
    >>> len(data), scene3d.load(data).vertices.shape
    (684, (8, 3))
    >>> scene3d.box().export("stl", ascii=True).splitlines()[0]
    b'solid'
    """

    extensions = (".stl",)
    mime = "model/stl"
    priority = TEXT_PRIORITY

    def recognizes(self, data: bytes) -> bool:
        if len(data) >= STL_HEADER + 4:
            count = struct.unpack_from("<I", data, STL_HEADER)[0]
            if len(data) == STL_HEADER + 4 + count * STL_RECORD:
                return True
        head = data[:512].lstrip()
        return head[:5].lower() == b"solid" and b"facet" in head

    def read(self, data: bytes, *, files: Callable[[str], bytes] | None = None) -> Node:
        if len(data) >= STL_HEADER + 4:
            count = struct.unpack_from("<I", data, STL_HEADER)[0]
            if len(data) == STL_HEADER + 4 + count * STL_RECORD:
                return _read_binary(data, count)
        return _read_text(data)

    def write(self, node: Node, *, name: str | None = None, ascii: bool = False, **options: Any) -> bytes:  # noqa: A002
        if options:
            raise TypeError(f"STL takes the option ascii= only, got {', '.join(options)}")
        found = merged(node, cut=True)
        corners = found.vertices[np.array(found.faces, dtype=np.intp).reshape(-1, 3)]
        colors = found.colors
        label = (node.name or "").replace("\n", " ")
        normals = face_normals(corners) if len(corners) else np.zeros((0, 3))
        kept = np.linalg.norm(normals, axis=1) > 0
        corners, normals = corners[kept], unit(normals[kept])
        colors = None if colors is None else colors[kept]
        if ascii:
            lines = [f"solid {label}".rstrip()]
            for normal, triangle in zip(normals.tolist(), corners.tolist(), strict=True):
                lines.append(f"  facet normal {_numbers(normal)}\n    outer loop")
                lines.extend(f"      vertex {_numbers(point)}" for point in triangle)
                lines.append("    endloop\n  endfacet")
            lines.append(f"endsolid {label}".rstrip() + "\n")
            return "\n".join(lines).encode("utf-8")
        records = np.zeros(len(corners), dtype=_RECORD)
        records["normal"], records["corners"] = normals, corners
        if colors is not None:
            levels = np.round(colors * ((1 << STL_COLOR_BITS) - 1)).astype(np.uint16)
            records["attribute"] = (1 << 15) | (levels[:, 0] << 10) | (levels[:, 1] << 5) | levels[:, 2]
        header = label.encode("utf-8", "replace")[:STL_HEADER].ljust(STL_HEADER, b" ")
        if header[:5].lower() == b"solid":
            header = (b"svgwriter " + header)[:STL_HEADER]
        return header + struct.pack("<I", len(corners)) + records.tobytes()


def _numbers(values: list[float]) -> str:
    return " ".join(repr(float(value)) for value in values)


def _weld(corners: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Triangle corners ``(T, 3, 3)`` as shared vertices and the triangles' indices into them."""
    flat = np.ascontiguousarray(corners.reshape(-1, 3))
    keys = flat.view(np.dtype((np.void, flat.dtype.itemsize * 3))).ravel()
    _, first, inverse = np.unique(keys, return_index=True, return_inverse=True)
    return flat[first].astype(float), inverse.reshape(-1, 3)


def _read_binary(data: bytes, count: int) -> Node:
    records = np.frombuffer(data, dtype=_RECORD, count=count, offset=STL_HEADER + 4)
    vertices, faces = _weld(records["corners"])
    colors = None
    attribute = records["attribute"].astype(np.uint32)
    reversed_bits = STL_COLOR_MAGIC in data[:STL_HEADER]
    valid = (attribute & (1 << 15)) == (0 if reversed_bits else (1 << 15))
    if count and attribute.any() and valid.any():
        mask = (1 << STL_COLOR_BITS) - 1
        channels = np.stack([(attribute >> 10) & mask, (attribute >> 5) & mask, attribute & mask], axis=-1)
        colors = channels[:, ::-1] if reversed_bits else channels
        colors = np.where(valid[:, None], colors / mask, 1.0)
    return make_mesh(vertices, faces, name=_header_name(data[:STL_HEADER]), face_colors=colors)


def _header_name(header: bytes) -> str | None:
    text = header.split(b"\x00", 1)[0].decode("utf-8", "replace").strip()
    return None if not text or text.startswith(STL_COLOR_MAGIC.decode()) else text


def _read_text(data: bytes) -> Node:
    head = data.lstrip()
    if head[:5].lower() != b"solid":
        raise ValueError("an STL file starts with 'solid' (text) or has 84 + 50 bytes per triangle (binary)")
    first = head.split(b"\n", 1)[0][5:].strip().decode("utf-8", "replace") or None
    try:
        points = np.array(_VERTEX.findall(data), dtype=float)
    except ValueError as error:
        raise ValueError(f"an STL vertex has a value that is not a number: {error}") from None
    if len(points) % 3:
        raise ValueError(f"an STL file has three vertices per facet, got {len(points)} vertices")
    if not len(points):
        raise ValueError("the STL file has no facets")
    vertices, faces = _weld(points.reshape(-1, 3, 3))
    return make_mesh(vertices, faces, name=first)


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
