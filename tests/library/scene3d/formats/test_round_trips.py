"""Writing models and reading them back: geometry, names, transforms, colors, normals and the kept source."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d

from .models import bounds, colors, kept, mesh, normals, parts

WRITTEN = ["glb", "gltf", "obj", "stl", "ply"]
POLYGONS = ["obj", "ply"]
"""Formats that keep polygon faces; the others cut them into triangles."""


def _area(node: scene3d.Node) -> float:
    """The surface area of every visible mesh at or below *node*, as placed under its parent."""
    from svgwriter.library.scene3d._math import face_normals, transform_points
    from svgwriter.library.scene3d.formats._shared import placed_meshes

    total = 0.0
    for piece, matrix in placed_meshes(node):
        points = transform_points(matrix, piece.vertices)
        total += sum(float(np.linalg.norm(face_normals(points[face][None])[0])) / 2 for face in piece.face_list())
    return total


def _scene() -> scene3d.Group3D:
    shop = scene3d.Group3D(name="shop")
    shop.add(scene3d.box(2, 1, 1, material=scene3d.Lambert("tomato", ambient=0.5), name="crate")).translate(1, 0.5, 0)
    shop.add(scene3d.sphere(0.5, segments=12, rings=6, material=scene3d.materials.glass(), name="ball")).translate(-1, 0.5, 0)
    shop.add(scene3d.pyramid(material=scene3d.Flat("gold"), name="roof")).rotate_y(30).scale(1, 2, 1)
    return shop


@pytest.mark.parametrize("name", WRITTEN)
def test_geometry_comes_back(name: str) -> None:
    shop = _scene()
    back = scene3d.load(shop.export(name), format=name)
    assert _area(back) == pytest.approx(_area(shop), rel=1e-5)
    assert np.allclose(bounds(back), bounds(shop), atol=1e-5)


@pytest.mark.parametrize("name", WRITTEN)
def test_the_format_is_found_from_the_content(name: str) -> None:
    assert kept(scene3d.load(scene3d.box().export(name))).format == name


@pytest.mark.parametrize("name", POLYGONS)
def test_polygon_faces_stay_polygons(name: str) -> None:
    house = scene3d.Mesh([[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0], [1, 3, 0]], [[0, 1, 2, 3], [3, 2, 4]])
    assert mesh(scene3d.load(house.export(name), format=name)).face_list() == [[0, 1, 2, 3], [3, 2, 4]]


def test_concave_faces_are_cut_into_triangles_that_cover_them() -> None:
    arrow = scene3d.Mesh([[0, 0, 0], [2, 1, 0], [0, 2, 0], [0.5, 1, 0]], [[0, 1, 2, 3]])
    for name in ("glb", "stl"):
        assert _area(scene3d.load(arrow.export(name), format=name)) == pytest.approx(_area(arrow))


def test_gltf_keeps_the_node_tree_with_names_and_transforms() -> None:
    shop = _scene()
    back = scene3d.load(shop.export("glb"))
    assert back.name == "shop" and [child.name for child in back.children] == ["crate", "ball", "roof"]
    for mine, theirs in zip(parts(shop), parts(back), strict=True):
        assert np.allclose(np.asarray(mine.t), np.asarray(theirs.t))
        assert np.allclose(mine.vertices, theirs.vertices, atol=1e-6)


def test_gltf_keeps_the_svgwriter_materials() -> None:
    back = scene3d.load(_scene().export("gltf"), format="gltf")
    crate, ball, roof = parts(back)
    assert type(crate.material) is scene3d.Lambert and crate.material.ambient == 0.5
    assert crate.material.color == "tomato"
    assert ball.material.opacity == pytest.approx(0.35) and ball.material.double_sided
    assert type(roof.material) is scene3d.Flat


def test_gltf_base_colors_are_written_in_linear_light() -> None:
    from svgwriter.library.scene3d.formats._gltf_read import split_glb

    document, _ = split_glb(scene3d.box(material=scene3d.Lambert("#808080")).export("glb"))
    factor = document["materials"][0]["pbrMetallicRoughness"]["baseColorFactor"]
    assert factor == pytest.approx([0.2158605, 0.2158605, 0.2158605, 1.0])


def test_a_gltf_material_without_svgwriter_extras_maps_its_base_color() -> None:
    import json

    document = json.loads(scene3d.box(material=scene3d.Lambert("#808080")).export("gltf"))
    del document["materials"][0]["extras"]
    back = mesh(scene3d.load(json.dumps(document).encode(), format="gltf"))
    assert type(back.material) is scene3d.Lambert
    assert back.material.rgb == pytest.approx((128 / 255,) * 3)


@pytest.mark.parametrize("name", ["glb", "gltf", "ply", "stl"])
def test_face_colors_come_back(name: str) -> None:
    paint = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 0], [0, 1, 1], [1, 0, 1]], dtype=float)
    painted = scene3d.Mesh(scene3d.box().vertices, scene3d.box().faces, face_colors=paint)
    back = scene3d.load(painted.export(name), format=name)
    triangles_per_face = 1 if name == "ply" else 2
    assert np.allclose(colors(back)[::triangles_per_face], paint, atol=1e-6)


def test_obj_colors_come_back_through_the_material_library(tmp_path: Path) -> None:
    pair = scene3d.Group3D()
    pair.add(scene3d.box(material=scene3d.Lambert("red", opacity=0.5), name="left")).translate(-1, 0, 0)
    pair.add(scene3d.box(material=scene3d.Lambert("blue"), name="right")).translate(1, 0, 0)
    written = pair.save(tmp_path / "pair.obj")
    assert sorted(path.name for path in tmp_path.iterdir()) == ["pair.mtl", "pair.obj"]
    left, right = parts(scene3d.load(written))
    assert (left.name, left.material.rgb, left.material.opacity) == ("left", (1.0, 0.0, 0.0), 0.5)
    assert right.material.rgb == (0.0, 0.0, 1.0)


def test_single_mesh_formats_keep_parts_apart_by_color() -> None:
    pair = scene3d.Group3D()
    pair.add(scene3d.box(material=scene3d.Flat("red")), scene3d.box(material=scene3d.Flat("blue")))
    back = scene3d.load(pair.export("ply"))
    assert colors(back)[[0, -1]].tolist() == [[1, 0, 0], [0, 0, 1]]
    assert mesh(scene3d.load(scene3d.box(material=scene3d.Flat("red")).export("ply"))).face_colors is None


@pytest.mark.parametrize("name", ["glb", "gltf", "obj", "ply"])
def test_vertex_normals_come_back(name: str) -> None:
    ring = scene3d.torus(segments=8, rings=6)
    back = mesh(scene3d.load(ring.export(name), format=name))
    assert not back._derived
    assert np.allclose(back.vertices, ring.vertices, atol=1e-6)
    assert np.allclose(normals(back), normals(ring), atol=1e-6)


def test_text_and_binary_variants() -> None:
    ball = scene3d.sphere(segments=8, rings=4)
    for name in ("stl", "ply"):
        text, binary = ball.export(name, ascii=True), ball.export(name)
        assert text.isascii()
        rows = [np.unique(mesh(scene3d.load(data)).vertices.round(6), axis=0) for data in (text, binary)]
        assert np.allclose(*rows, atol=1e-6)
    with pytest.raises(TypeError, match="ascii="):
        ball.export("stl", binary=True)


def test_ply_and_obj_keep_positions_to_the_last_digit() -> None:
    odd = scene3d.Mesh([[0.1, 0.2, 0.3], [1 / 3, 0, 0], [0, np.pi, 0]], [[0, 1, 2]])
    for name in ("ply", "obj"):
        assert mesh(scene3d.load(odd.export(name), format=name)).vertices.tolist() == odd.vertices.tolist()


def test_hidden_nodes_are_left_out_and_mirrors_keep_faces_outward() -> None:
    group = scene3d.Group3D()
    group.add(scene3d.box(), scene3d.sphere()).__getitem__(1).visible = False
    group.children[0].scale(-1, 1, 1)
    for name in ("stl", "ply", "obj", "glb"):
        back = scene3d.load(group.export(name), format=name)
        shell = back if isinstance(back, scene3d.Mesh) else next(item for item in back.walk() if isinstance(item, scene3d.Mesh))
        centers = shell.vertices[shell.faces].mean(axis=1)
        assert ((shell.face_normals * centers).sum(axis=1) > 0).all(), name
        assert len([item for item in back.walk() if isinstance(item, scene3d.Mesh)]) == 1


def test_layouts_are_written_with_their_places() -> None:
    row = scene3d.Stack3D(gap=1)
    row.add(scene3d.box(), scene3d.box())
    back = scene3d.load(row.export("glb"))
    assert np.allclose(bounds(back), bounds(row))


def test_an_unchanged_model_saves_as_its_own_bytes(tmp_path: Path) -> None:
    original = tmp_path / "shop.glb"
    _scene().save(original)
    model = scene3d.load(original)
    assert model.source is not None and model.source.name == "shop.glb"
    assert model.save(tmp_path / "copy.glb").read_bytes() == original.read_bytes()
    assert model.export("glb") == original.read_bytes()
    assert model.export("stl") != b"" and model.source is not None


def test_an_unchanged_obj_saves_with_its_material_library(tmp_path: Path) -> None:
    source = Path(__file__).parent / "data"
    model = scene3d.load(source / "two_parts.obj")
    folder = tmp_path / "out"
    folder.mkdir()
    model.save(folder / "copy.obj")
    assert (folder / "copy.obj").read_bytes() == (source / "two_parts.obj").read_bytes()
    assert (folder / "two_parts.mtl").read_bytes() == (source / "two_parts.mtl").read_bytes()


@pytest.mark.parametrize("change", ["move", "material", "paint", "add", "rename", "hide"])
def test_any_change_drops_the_source(change: str) -> None:
    model = scene3d.load(_scene().export("glb"))
    crate = parts(model)[0]
    if change == "move":
        crate.translate(0, 1, 0)
    elif change == "material":
        crate.material = scene3d.Flat("teal")
    elif change == "paint":
        crate.material.color = "teal"
    elif change == "add":
        model.add(scene3d.box())
    elif change == "rename":
        crate.name = "box"
    else:
        crate.visible = False
    assert model.source is None
    assert model.export("glb") != kept(scene3d.load(_scene().export("glb"))).data


def test_drawing_does_not_drop_the_source() -> None:
    model = scene3d.load(_scene().export("glb"))
    scene3d.View3D(model, scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=20, distance=8))
    assert model.source is not None


def test_options_write_afresh_and_a_material_on_loading_paints_every_mesh() -> None:
    data = scene3d.box().export("stl", ascii=True)
    model = mesh(scene3d.load(data, material="flat"))
    assert type(model.material) is scene3d.Flat and model.source is not None
    assert model.export("stl") == data
    assert len(model.export("stl", ascii=False)) == 84 + 12 * 50


def test_loaded_models_render_in_a_view() -> None:
    model = scene3d.load(_scene().export("glb"))
    camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=20, distance=8)
    drawn, expected = scene3d.View3D(model, camera), scene3d.View3D(_scene(), camera)
    assert drawn.faces and drawn.bbox is not None and expected.bbox is not None
    assert np.allclose(tuple(drawn.bbox), tuple(expected.bbox), atol=0.01)


def test_saving_needs_a_known_writable_format(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="from its extension"):
        scene3d.box().save(tmp_path / "box.xyz")
    with pytest.raises(ValueError, match="only reads"):
        scene3d.box().save(tmp_path / "box.off")


def test_formats_are_a_registry_with_a_catalog() -> None:
    assert scene3d.formats.list() == sorted(svg.registry.mesh_format.list())
    assert scene3d.formats.get("glb") is scene3d.formats.Glb
    assert "mesh_format" in svg.registry.list("platform")


def test_a_registered_format_is_found_by_extension_and_content(tmp_path: Path) -> None:
    @svg.registry.mesh_format(name="zz-points")
    class Points(scene3d.MeshFormat):
        extensions = (".zzp",)
        binary = False

        def recognizes(self, data: bytes) -> bool:
            return data.startswith(b"ZZP")

        def read(self, data: bytes, *, files: object = None) -> scene3d.Node:
            corners = np.array(data.split()[1:], dtype=float).reshape(-1, 3)
            return scene3d.Mesh(corners, [list(range(len(corners)))])

        def write(self, node: scene3d.Node, *, name: str | None = None, **options: object) -> bytes:
            return b"ZZP " + b" ".join(str(value).encode() for value in node.vertices.ravel())  # type: ignore[attr-defined]

    try:
        written = scene3d.Mesh([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]]).save(tmp_path / "tri.zzp")
        assert mesh(scene3d.load(written)).vertices.shape == (3, 3)
        assert kept(scene3d.load(written.read_bytes())).format == "zz-points"
        assert "zz-points" in scene3d.formats.list()
    finally:
        svg.registry.mesh_format.unregister("zz-points")
