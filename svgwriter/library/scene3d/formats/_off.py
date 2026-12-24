"""
OFF: the Object File Format of geometry tools, one mesh of polygon faces with optional colors (read only).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ...._internal._presets import MESH_FORMATS
from ._base import MeshFormat
from ._constants import OFF_HEADERS, TEXT_PRIORITY
from ._shared import make_mesh

if TYPE_CHECKING:
    from collections.abc import Callable

    from ..world import Node

__all__ = ["Off"]


@MESH_FORMATS.register(name="off")
class Off(MeshFormat):
    """OFF (``.off``): polygon meshes from geometry software, read only.

    Reads ``OFF``, ``COFF`` (vertex colors), ``NOFF`` (normals) and ``CNOFF`` text files; colors after a
    face's indices or a vertex's position are 0-255 integers or 0-1 numbers, and vertex colors become face
    colors (each face the mean of its corners).

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> triangle = scene3d.load(b"OFF\\n3 1 0\\n0 0 0\\n1 0 0\\n0 1 0\\n3 0 1 2 255 0 0\\n")
    >>> triangle.face_colors.tolist()
    [[1.0, 0.0, 0.0]]
    """

    extensions = (".off",)
    mime = "application/x-off"
    binary = False
    priority = TEXT_PRIORITY

    def recognizes(self, data: bytes) -> bool:
        words = _lines(data[:256])
        return bool(words) and words[0][0] in OFF_HEADERS

    def read(self, data: bytes, *, files: Callable[[str], bytes] | None = None) -> Node:
        rows = _lines(data)
        if not rows or not rows[0][0].endswith("OFF"):
            raise ValueError("an OFF file starts with 'OFF'")
        keyword = rows[0][0]
        if keyword not in OFF_HEADERS:
            raise ValueError(f"OFF files start with {', '.join(OFF_HEADERS)}, got {keyword!r}")
        counts = rows[0][1:] if len(rows[0]) > 1 else rows[1]
        rest = rows[1:] if len(rows[0]) > 1 else rows[2:]
        try:
            vertex_count, face_count = int(counts[0]), int(counts[1])
            if len(rest) < vertex_count + face_count:
                raise ValueError(f"the OFF file lists {vertex_count} vertices and {face_count} faces, "
                                 f"but has {len(rest)} rows")
            table = [[float(value) for value in row] for row in rest[:vertex_count]]
            points = np.array([row[:3] for row in table], dtype=float)
            normals = colors = None
            extra = 3
            if "N" in keyword:
                normals = np.array([row[3:6] for row in table], dtype=float)
                extra = 6
            if keyword.startswith("C"):
                colors = _scaled(np.array([row[extra:extra + 3] for row in table], dtype=float))
            faces: list[list[int]] = []
            tints: list[list[float]] = []
            for row in rest[vertex_count:vertex_count + face_count]:
                size = int(row[0])
                faces.append([int(value) for value in row[1:1 + size]])
                tints.append([float(value) for value in row[1 + size:4 + size]])
        except (IndexError, ValueError) as error:
            raise ValueError(f"damaged OFF file: {error}") from None
        face_colors = _scaled(np.array(tints, dtype=float)) if tints and all(len(tint) == 3 for tint in tints) else None
        return make_mesh(points, faces, vertex_colors=colors, face_colors=face_colors, normals=normals)


def _lines(data: bytes) -> list[list[str]]:
    """The rows of words of an OFF file, comments and blank lines left out."""
    rows = []
    for raw in data.decode("utf-8", "replace").splitlines():
        words = raw.split("#", 1)[0].split()
        if words:
            rows.append(words)
    return rows


def _scaled(colors: np.ndarray) -> np.ndarray:
    """Colors from 0 to 1, from 0-255 integers when any channel is above 1."""
    return colors / 255.0 if colors.size and colors.max() > 1.0 else colors


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
