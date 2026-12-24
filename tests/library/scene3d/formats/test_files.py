"""Reading hand-written model files of each format, to the letter of its spec."""

from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d

from .models import colors, kept, mesh, normals, parts

DATA = Path(__file__).parent / "data"


def _glb(document: dict, chunk: bytes) -> bytes:
    text = json.dumps(document).encode()
    text += b" " * (-len(text) % 4)
    chunk += b"\x00" * (-len(chunk) % 4)
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(chunk), 0x004E4942) + chunk
    return b"glTF" + struct.pack("<II", 2, 12 + len(body)) + body


def _rich_glb() -> bytes:
    """A parent node turned a quarter about y and moved, holding a child quad and a red unlit material.

    The quad's positions and colors are interleaved (stride 16: three floats and four normalized bytes);
    one position is replaced by a sparse accessor.
    """
    positions = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 9, 0]], dtype="<f4")
    colors = np.array([[255, 0, 0, 255], [255, 0, 0, 255], [0, 0, 255, 255], [0, 0, 255, 255]], dtype="<u1")
    interleaved = b"".join(row.tobytes() + tint.tobytes() for row, tint in zip(positions, colors, strict=True))
    indices = np.array([0, 1, 2, 0, 2, 3], dtype="<u2").tobytes() + b"\x00" * 4
    sparse_index = np.array([3], dtype="<u1").tobytes() + b"\x00" * 3
    sparse_value = np.array([0, 1, 0], dtype="<f4").tobytes()
    chunk = interleaved + indices + sparse_index + sparse_value
    document = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"name": "shop", "nodes": [0, 2]}],
        "nodes": [
            {"name": "stand", "translation": [2, 0, 0], "rotation": [0, 0.7071067811865476, 0, 0.7071067811865476],
             "children": [1]},
            {"name": "sign", "mesh": 0, "scale": [2, 2, 2]},
            {"name": "marker", "matrix": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 3, 0, 1]},
        ],
        "meshes": [{"name": "quad", "primitives": [
            {"attributes": {"POSITION": 0, "COLOR_0": 1}, "indices": 2, "material": 0}]}],
        "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 0.5]}, "alphaMode": "BLEND",
                       "doubleSided": True, "extensions": {"KHR_materials_unlit": {}}}],
        "extensionsUsed": ["KHR_materials_unlit"],
        "buffers": [{"byteLength": len(chunk)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": 64, "byteStride": 16, "target": 34962},
            {"buffer": 0, "byteOffset": 64, "byteLength": 12, "target": 34963},
            {"buffer": 0, "byteOffset": 80, "byteLength": 1},
            {"buffer": 0, "byteOffset": 84, "byteLength": 12},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3", "min": [0, 0, 0], "max": [1, 9, 0],
             "sparse": {"count": 1, "indices": {"bufferView": 2, "componentType": 5121},
                        "values": {"bufferView": 3}}},
            {"bufferView": 0, "byteOffset": 12, "componentType": 5121, "normalized": True, "count": 4, "type": "VEC4"},
            {"bufferView": 1, "componentType": 5123, "count": 6, "type": "SCALAR"},
        ],
    }
    return _glb(document, chunk)


def test_the_minimal_gltf_triangle() -> None:
    triangle = scene3d.load(DATA / "triangle.gltf")
    assert isinstance(triangle, scene3d.Mesh)
    assert triangle.vertices.tolist() == [[0, 0, 0], [1, 0, 0], [0, 1, 0]]
    assert triangle.faces.tolist() == [[0, 1, 2]]
    assert triangle.material.rgb == (1.0, 1.0, 1.0)


def test_a_glb_with_a_node_tree_interleaved_data_sparse_values_and_an_unlit_material() -> None:
    shop = scene3d.load(_rich_glb())
    assert shop.name == "shop" and [child.name for child in shop.children] == ["stand", "marker"]
    stand, marker = shop.children
    sign = stand.children[0]
    assert isinstance(sign, scene3d.Mesh) and sign.name == "sign"
    assert sign.vertices[3].tolist() == [0, 1, 0]
    assert np.allclose(np.asarray(stand.t)[:3, 3], [2, 0, 0])
    assert np.allclose(np.asarray(sign.world_matrix)[:3, :3], [[0, 0, 2], [0, 2, 0], [-2, 0, 0]], atol=1e-12)
    assert marker.position == (0.0, 3.0, 0.0)
    assert isinstance(sign.material, scene3d.Flat)
    assert sign.material.opacity == 0.5 and sign.material.double_sided
    assert sign.face_colors is not None
    first, second = sign.face_colors.tolist()
    assert first == pytest.approx([0.8360, 0, 0.6125], abs=1e-3)
    assert second == pytest.approx([0.6125, 0, 0.8360], abs=1e-3)


def test_a_gltf_with_its_buffer_in_a_file_beside_it(tmp_path: Path) -> None:
    points = np.array([[0, 0, 0], [1, 0, 0], [0, 0, -1]], dtype="<f4").tobytes()
    (tmp_path / "piece.bin").write_bytes(points)
    document = {"asset": {"version": "2.0"}, "nodes": [{"mesh": 0}],
                "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
                "buffers": [{"uri": "piece.bin", "byteLength": 36}],
                "bufferViews": [{"buffer": 0, "byteLength": 36}],
                "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"}]}
    (tmp_path / "piece.gltf").write_text(json.dumps(document), encoding="utf-8")
    piece = mesh(scene3d.load(tmp_path / "piece.gltf"))
    assert piece.faces.tolist() == [[0, 1, 2]]
    assert dict(kept(piece).files) == {"piece.bin": points}
    with pytest.raises(FileNotFoundError, match="load it from its path"):
        scene3d.load((tmp_path / "piece.gltf").read_bytes())


def test_gltf_files_reaching_outside_their_folder_or_needing_other_extensions_raise(tmp_path: Path) -> None:
    document = {"asset": {"version": "2.0"}, "nodes": [{"mesh": 0}],
                "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
                "buffers": [{"uri": "../secret.bin", "byteLength": 36}],
                "bufferViews": [{"buffer": 0, "byteLength": 36}],
                "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"}]}
    (tmp_path / "away.gltf").write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError, match="outside the model's folder"):
        scene3d.load(tmp_path / "away.gltf")
    squeezed = {"asset": {"version": "2.0"}, "extensionsRequired": ["KHR_draco_mesh_compression"]}
    with pytest.raises(ValueError, match="KHR_draco_mesh_compression"):
        scene3d.load(json.dumps(squeezed).encode(), format="gltf")
    with pytest.raises(ValueError, match="only glTF 2"):
        scene3d.load(json.dumps({"asset": {"version": "1.0"}}).encode(), format="gltf")


def test_gltf_strips_and_fans() -> None:
    points = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], dtype="<f4").tobytes()
    for mode, expected in ((5, [[0, 1, 2], [1, 3, 2]]), (6, [[0, 1, 2], [0, 2, 3]])):
        document = {"asset": {"version": "2.0"}, "nodes": [{"mesh": 0}],
                    "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "mode": mode}]}],
                    "buffers": [{"byteLength": 48}], "bufferViews": [{"buffer": 0, "byteLength": 48}],
                    "accessors": [{"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3"}]}
        assert mesh(scene3d.load(_glb(document, points))).faces.tolist() == expected


def test_an_obj_with_objects_groups_normals_relative_indices_and_a_material_library() -> None:
    model = scene3d.load(DATA / "two_parts.obj")
    floor, roof = parts(model)
    assert floor.name == "floor" and roof.name == "roof"
    assert floor.face_sizes.tolist() == [4] and floor.material.rgb == (1.0, 0.0, 0.0)
    assert normals(floor).tolist() == [[0, 1, 0]] * 4
    assert roof.faces.tolist() == [[0, 1, 2], [0, 2, 3]]
    assert roof.vertices[2].tolist() == [0.5, 2, 0]
    assert colors(roof).tolist() == [[0, 0, 1], [0, 1, 0]]
    assert roof.material.opacity == 0.75
    assert set(kept(model).files) == {"two_parts.mtl"}


def test_an_obj_from_bytes_reads_without_its_material_library() -> None:
    with pytest.warns(UserWarning, match="materials are not read"):
        model = scene3d.load((DATA / "two_parts.obj").read_bytes())
    assert parts(model)[0].material.rgb == scene3d.Lambert().rgb


def test_obj_vertex_colors_become_face_colors() -> None:
    text = b"v 0 0 0 1 0 0\nv 1 0 0 1 0 0\nv 0 1 0 0 0 1\nf 1 2 3\n"
    assert colors(scene3d.load(text, format="obj")).round(6).tolist() == [[0.666667, 0, 0.333333]]


def test_an_obj_library_outside_its_folder_is_not_read(tmp_path: Path) -> None:
    (tmp_path / "part.obj").write_text("mtllib ../away.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")
    with pytest.warns(UserWarning, match="outside the model's folder"):
        scene3d.load(tmp_path / "part.obj")


def test_an_ascii_stl_square_welds_its_corners() -> None:
    square = mesh(scene3d.load(DATA / "square.stl"))
    assert square.name == "square" and len(square.vertices) == 4 and len(square.faces) == 2
    assert square.face_normals.tolist() == [[0, 0, 1], [0, 0, 1]]


def _binary_stl(header: bytes, attributes: list[int]) -> bytes:
    triangles = [((0, 0, 1), ((0, 0, 0), (1, 0, 0), (1, 1, 0))), ((0, 0, 1), ((0, 0, 0), (1, 1, 0), (0, 1, 0)))]
    body = b"".join(struct.pack("<12fH", *normal, *(value for corner in corners for value in corner), attribute)
                    for (normal, corners), attribute in zip(triangles, attributes, strict=True))
    return header.ljust(80, b"\x00") + struct.pack("<I", len(triangles)) + body


def test_binary_stl_colors_both_ways_of_packing_them() -> None:
    red, blue = (1 << 15) | (31 << 10), (1 << 15) | 31
    square = mesh(scene3d.load(_binary_stl(b"square", [red, blue])))
    assert square.name == "square" and colors(square).tolist() == [[1, 0, 0], [0, 0, 1]]
    flipped = mesh(scene3d.load(_binary_stl(b"COLOR=\xff\xff\xff\xff", [31, 31 << 10])))
    assert flipped.name is None and colors(flipped).tolist() == [[1, 0, 0], [0, 0, 1]]
    plain = mesh(scene3d.load(_binary_stl(b"solid but binary", [0, 0])))
    assert plain.face_colors is None and len(plain.faces) == 2


def test_an_ascii_ply_with_vertex_colors_and_an_extra_element() -> None:
    model = mesh(scene3d.load(DATA / "colored.ply"))
    assert model.face_sizes.tolist() == [4, 3]
    assert colors(model).round(6).tolist() == [[1, 0, 0], [0.666667, 0, 0.333333]]


def test_a_big_endian_binary_ply_with_face_colors_and_normals() -> None:
    header = (b"ply\nformat binary_big_endian 1.0\nelement vertex 3\nproperty double x\nproperty double y\n"
              b"property double z\nproperty float nx\nproperty float ny\nproperty float nz\nelement face 1\n"
              b"property list uchar uint vertex_indices\nproperty uchar red\nproperty uchar green\nproperty uchar blue\n"
              b"end_header\n")
    rows = b"".join(struct.pack(">3d3f", *point, 0, 0, 1) for point in ((0, 0, 0), (2, 0, 0), (0, 2, 0)))
    face = struct.pack(">B3I3B", 3, 0, 1, 2, 0, 255, 0)
    model = mesh(scene3d.load(header + rows + face))
    assert model.vertices.tolist() == [[0, 0, 0], [2, 0, 0], [0, 2, 0]]
    assert normals(model).tolist() == [[0, 0, 1]] * 3
    assert colors(model).tolist() == [[0, 1, 0]]


def test_a_binary_ply_with_faces_of_different_sizes() -> None:
    header = (b"ply\nformat binary_little_endian 1.0\nelement vertex 5\nproperty float x\nproperty float y\n"
              b"property float z\nelement face 2\nproperty list uchar int vertex_indices\nend_header\n")
    rows = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0.5, 2, 0]], dtype="<f4").tobytes()
    faces = struct.pack("<B4i", 4, 0, 1, 2, 3) + struct.pack("<B3i", 3, 3, 2, 4)
    assert mesh(scene3d.load(header + rows + faces)).face_list() == [[0, 1, 2, 3], [3, 2, 4]]


def test_an_off_pyramid_with_comments_and_a_face_color() -> None:
    pyramid = mesh(scene3d.load(DATA / "pyramid.off"))
    assert pyramid.face_sizes.tolist() == [4, 3, 3, 3, 3]
    assert pyramid.face_colors is None


def test_off_colors_after_faces_and_vertices() -> None:
    colored = b"OFF\n3 1 0\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2 1.0 0.5 0.0\n"
    assert colors(scene3d.load(colored)).tolist() == [[1.0, 0.5, 0.0]]
    tinted = b"COFF 3 1 0\n0 0 0 255 0 0 255\n1 0 0 255 0 0 255\n0 1 0 0 0 255 255\n3 0 1 2\n"
    assert colors(scene3d.load(tinted)).round(6).tolist() == [[0.666667, 0, 0.333333]]


@pytest.mark.parametrize("damaged", [b"glTF\x02\x00\x00\x00\xff\x00\x00\x00", b"ply\nformat weird 1.0\nend_header\n",
                                     b"OFF\n3 1 0\n0 0 0\n", b"solid x\nendsolid x\n"])
def test_damaged_files_raise_value_errors(damaged: bytes) -> None:
    with pytest.raises(ValueError):
        scene3d.load(damaged)


def test_unknown_content_and_names_raise() -> None:
    with pytest.raises(ValueError, match="can't tell the 3D format"):
        scene3d.load(b"\x01\x02 not a model")
    with pytest.raises(svg.errors.UnknownNameError, match="mesh_format"):
        scene3d.load(b"", format="fbxx")


def test_each_format_has_its_mime_type_and_is_told_from_its_content() -> None:
    mimes = {name: svg.registry.mesh_format.get(name).mime for name in ("glb", "gltf", "obj", "stl", "ply", "off")}
    assert mimes == {"glb": "model/gltf-binary", "gltf": "model/gltf+json", "obj": "model/obj", "stl": "model/stl",
                     "ply": "application/x-ply", "off": "application/x-off"}
    crate = scene3d.box()
    for name in ("glb", "gltf", "obj", "stl", "ply"):
        assert kept(scene3d.load(crate.export(name))).format == name
    assert kept(scene3d.load(crate.export("stl", ascii=True))).format == "stl"
    assert kept(scene3d.load(b"OFF\n3 1 0\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2\n")).format == "off"
