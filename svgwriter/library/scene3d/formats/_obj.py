"""
Wavefront OBJ: named parts of polygon faces as text, colors in a material library (``.mtl``) beside it.
"""

from __future__ import annotations

import warnings
from typing import TYPE_CHECKING, Any

import numpy as np

from ...._internal._presets import MESH_FORMATS
from .._math import transform_normals, transform_points
from ._base import MeshFormat
from ._constants import LOOSE_PRIORITY
from ._shared import color_material, make_mesh, mesh_colors, placed_meshes, single

if TYPE_CHECKING:
    from collections.abc import Callable

    from ..mesh import Mesh
    from ..world import Node

__all__ = ["Obj"]

_KEYWORDS = (b"v ", b"vn ", b"vt ", b"f ", b"o ", b"g ", b"mtllib ", b"usemtl ", b"s ")


@MESH_FORMATS.register(name="obj")
class Obj(MeshFormat):
    """Wavefront OBJ (``.obj``): text meshes of named parts, the common exchange format of 3D tools.

    Reading makes one mesh per object or group (``o``, ``g``) with its polygon faces and normals; colors
    come from the material library the file names (``mtllib``, diffuse ``Kd`` and opacity ``d``), read
    when the model is loaded from its path, or from vertex colors written after positions. Writing keeps
    each mesh as a named object; :meth:`companions` gives the material library with one material per color,
    which ``node.save`` writes beside the file.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> text = scene3d.box(name="crate").export("obj")
    >>> text.splitlines()[1:3]
    [b'o crate', b'v -0.5 -0.5 -0.5']
    >>> part = scene3d.load(text)
    >>> part.name, part.face_sizes.tolist()
    ('crate', [4, 4, 4, 4, 4, 4])
    """

    extensions = (".obj",)
    mime = "model/obj"
    binary = False
    priority = LOOSE_PRIORITY

    def recognizes(self, data: bytes) -> bool:
        lines = [line.strip() for line in data[:2048].splitlines()]
        lines = [line for line in lines if line and not line.startswith(b"#")]
        return bool(lines) and b"\x00" not in data[:2048] and lines[0].startswith(_KEYWORDS) and any(
            line.startswith(b"v ") for line in lines)

    def read(self, data: bytes, *, files: Callable[[str], bytes] | None = None) -> Node:
        points: list[list[float]] = []
        tints: list[list[float]] = []
        normals: list[list[float]] = []
        library: dict[str, tuple[list[float] | None, float]] = {}
        parts: list[tuple[str | None, list[list[tuple[int, int]]], list[str | None]]] = []
        name: str | None = None
        faces: list[list[tuple[int, int]]] = []
        uses: list[str | None] = []
        current: str | None = None
        for number, raw in enumerate(data.decode("utf-8", "replace").replace("\\\n", " ").splitlines(), 1):
            words = raw.split("#", 1)[0].split()
            if not words:
                continue
            keyword, values = words[0], words[1:]
            try:
                if keyword == "v":
                    points.append([float(value) for value in values[:3]])
                    if len(values) >= 6:
                        tints.append([float(value) for value in values[3:6]])
                elif keyword == "vn":
                    normals.append([float(value) for value in values[:3]])
                elif keyword == "f":
                    faces.append([_corner(value, len(points), len(normals)) for value in values])
                    uses.append(current)
                elif keyword in ("o", "g"):
                    if faces:
                        parts.append((name, faces, uses))
                        faces, uses = [], []
                    name = " ".join(values) or None
                elif keyword == "usemtl":
                    current = " ".join(values)
                elif keyword == "mtllib":
                    library.update(_library(" ".join(values), files))
            except (ValueError, IndexError) as error:
                raise ValueError(f"line {number} of the OBJ file: {error}") from None
        if faces:
            parts.append((name, faces, uses))
        if not parts:
            raise ValueError("the OBJ file has no faces")
        vertex_tints = np.array(tints) if len(tints) == len(points) and tints else None
        return single([_part(part, np.array(points, dtype=float), normals, vertex_tints, library) for part in parts])

    def write(self, node: Node, *, name: str | None = None, **options: Any) -> bytes:
        if options:
            raise TypeError(f"OBJ takes no options, got {', '.join(options)}")
        lines = ["# made by svgwriter"]
        colors = _palette(node)
        if name is not None and colors:
            lines.append(f"mtllib {name}.mtl")
        start = normal_start = 1
        for number, (mesh, matrix) in enumerate(placed_meshes(node)):
            lines.append(f"o {mesh.name or f'mesh{number + 1}'}")
            lines.extend(f"v {_numbers(point)}" for point in transform_points(matrix, mesh.vertices).tolist())
            normals = None if mesh.vertex_normals is None else transform_normals(matrix, mesh.vertex_normals)
            if normals is not None:
                lines.extend(f"vn {_numbers(normal)}" for normal in normals.tolist())
            flipped = np.linalg.det(matrix[:3, :3]) < 0
            keys = [_key(color, mesh.material.opacity) for color in mesh_colors(mesh)]
            used = None
            for face, key in zip(mesh.face_list(), keys, strict=True):
                if name is not None and colors and key != used:
                    lines.append(f"usemtl {colors[key]}")
                    used = key
                corners = face[::-1] if flipped else face
                if normals is None:
                    lines.append("f " + " ".join(str(index + start) for index in corners))
                else:
                    lines.append("f " + " ".join(f"{index + start}//{index + normal_start}" for index in corners))
            start += len(mesh.vertices)
            normal_start += 0 if normals is None else len(normals)
        return ("\n".join(lines) + "\n").encode("utf-8")

    def companions(self, node: Node, *, name: str, **options: Any) -> dict[str, bytes]:
        colors = _palette(node)
        if not colors:
            return {}
        lines = ["# made by svgwriter"]
        for (red, green, blue, opacity), label in colors.items():
            lines += [f"newmtl {label}", f"Kd {red} {green} {blue}", f"d {opacity}", ""]
        return {f"{name}.mtl": "\n".join(lines).encode("utf-8")}


def _numbers(values: list[float]) -> str:
    return " ".join(repr(float(value) + 0.0) for value in values)


def _key(color: np.ndarray, opacity: float) -> tuple[float, float, float, float]:
    red, green, blue = (round(float(value), 6) for value in color)
    return (red, green, blue, round(float(opacity), 6))


def _palette(node: Node) -> dict[tuple[float, float, float, float], str]:
    """One material name per color and opacity of the faces at or below *node*, in the order they appear."""
    found: dict[tuple[float, float, float, float], str] = {}
    for mesh, _ in placed_meshes(node):
        for color in np.unique(mesh_colors(mesh), axis=0) if mesh.face_colors is not None else mesh_colors(mesh)[:1]:
            found.setdefault(_key(color, mesh.material.opacity), f"color{len(found) + 1}")
    return found


def _corner(value: str, points: int, normals: int) -> tuple[int, int]:
    """An ``f`` corner (``v``, ``v/t``, ``v//n``, ``v/t/n``) as 0-based vertex and normal indices (-1: none)."""
    fields = value.split("/")
    vertex = int(fields[0])
    vertex = vertex - 1 if vertex > 0 else points + vertex
    normal = -1
    if len(fields) == 3 and fields[2]:
        normal = int(fields[2])
        normal = normal - 1 if normal > 0 else normals + normal
    if not 0 <= vertex < points:
        raise IndexError(f"face corner {value!r} names a missing vertex")
    return vertex, normal


def _library(name: str, files: Callable[[str], bytes] | None) -> dict[str, tuple[list[float] | None, float]]:
    """Diffuse color and opacity of each material of the library *name*; none when it can't be read."""
    if files is None:
        return {}
    try:
        text = files(name).decode("utf-8", "replace")
    except (FileNotFoundError, ValueError) as error:
        warnings.warn(f"the OBJ model's materials are not read: {error}", stacklevel=4)
        return {}
    found: dict[str, tuple[list[float] | None, float]] = {}
    current = None
    for raw in text.splitlines():
        words = raw.split("#", 1)[0].split()
        if not words:
            continue
        if words[0] == "newmtl":
            current = " ".join(words[1:])
            found[current] = (None, 1.0)
        elif current is not None and words[0] == "Kd" and len(words) >= 4:
            found[current] = ([float(value) for value in words[1:4]], found[current][1])
        elif current is not None and words[0] in ("d", "Tr") and len(words) >= 2:
            value = float(words[1])
            found[current] = (found[current][0], value if words[0] == "d" else 1.0 - value)
    return found


def _part(part: tuple[str | None, list[list[tuple[int, int]]], list[str | None]], points: np.ndarray,
          normals: list[list[float]], tints: np.ndarray | None,
          library: dict[str, tuple[list[float] | None, float]]) -> Mesh:
    """One object of an OBJ file as a mesh over only the vertices (and vertex-normal pairs) it uses."""
    name, faces, uses = part
    with_normals = bool(normals) and all(normal >= 0 for face in faces for _, normal in face)
    keys = sorted({corner if with_normals else (corner[0], -1) for face in faces for corner in face})
    index = {key: number for number, key in enumerate(keys)}
    table = [[index[corner if with_normals else (corner[0], -1)] for corner in face] for face in faces]
    vertices = points[[vertex for vertex, _ in keys]]
    normal_table = np.array(normals, dtype=float)[[normal for _, normal in keys]] if with_normals else None
    looks = [library.get(use) if use is not None else None for use in uses]
    colors = [look[0] if look is not None else None for look in looks]
    material = None
    face_colors = None
    if any(color is not None for color in colors):
        if all(color == colors[0] for color in colors):
            material = color_material(colors[0], looks[0][1] if looks[0] else 1.0)
        else:
            fill = np.array([color if color is not None else [1.0, 1.0, 1.0] for color in colors], dtype=float)
            opacity = min(look[1] if look is not None else 1.0 for look in looks)
            material, face_colors = color_material(None, opacity), fill
    vertex_tints = None if tints is None else tints[[vertex for vertex, _ in keys]]
    return make_mesh(vertices, table, name=name, material=material, face_colors=face_colors,
                     vertex_colors=vertex_tints, normals=normal_table)


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
