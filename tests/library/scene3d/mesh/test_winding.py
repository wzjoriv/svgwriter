"""Turning faces around: flip_normals and orient, on built, mixed and read-in meshes."""

import numpy as np
import pytest

from vecscript import scene3d


def _soup_stl(mesh: scene3d.Mesh, reverse: bool) -> bytes:
    lines = ["solid soup"]
    for face in mesh.face_list():
        corners = [mesh.vertices[i] for i in (face[::-1] if reverse else face)]
        for k in range(1, len(corners) - 1):
            lines += ["facet normal 0 0 0", "outer loop"]
            lines += [f"vertex {p[0]} {p[1]} {p[2]}" for p in (corners[0], corners[k], corners[k + 1])]
            lines += ["endloop", "endfacet"]
    return ("\n".join([*lines, "endsolid soup"]) + "\n").encode()


def test_flip_normals_reverses_every_face_and_twice_is_the_original() -> None:
    cube = scene3d.box()
    flipped = cube.flip_normals()
    assert np.allclose(flipped.face_normals, -cube.face_normals)
    assert flipped.closed and flipped.flip_normals().face_list() == cube.face_list()
    assert cube.face_list() != flipped.face_list()


def test_orient_mends_an_inside_out_mesh() -> None:
    inside_out = scene3d.sphere(1, segments=12, rings=6).flip_normals()
    mended = inside_out.orient()
    outward = np.einsum("ij,ij->i", mended.face_normals, mended.vertices[mended.faces].mean(axis=1))
    assert (outward > 0).all() and mended.volume > 0


def test_orient_mends_faces_wound_the_wrong_way() -> None:
    cube = scene3d.box(2, 1, 1)
    faces = cube.face_list()
    for index in (0, 3, 4):
        faces[index] = faces[index][::-1]
    mixed = scene3d.Mesh(cube.vertices, faces)
    assert not mixed.closed
    mended = mixed.orient()
    assert mended.closed and mended.volume == pytest.approx(2.0)
    assert np.allclose(mended.face_normals, cube.face_normals)


def test_orient_leaves_a_good_mesh_alone() -> None:
    cube = scene3d.box()
    assert cube.orient().face_list() == cube.face_list()


@pytest.mark.parametrize("reverse", [False, True])
def test_a_read_in_triangle_soup_faces_out(reverse: bool) -> None:
    read = scene3d.load(_soup_stl(scene3d.box(), reverse), "stl")
    assert isinstance(read, scene3d.Mesh)
    mended = read.orient()
    assert mended.closed and mended.volume == pytest.approx(1.0)


def test_each_piece_faces_out_on_its_own() -> None:
    left, right = scene3d.box(), scene3d.box().flip_normals()
    vertices = np.vstack([left.vertices - (2, 0, 0), right.vertices + (2, 0, 0)])
    faces = left.face_list() + [[i + len(left.vertices) for i in face] for face in right.face_list()]
    mended = scene3d.Mesh(vertices, faces).orient()
    assert mended.closed and mended.volume == pytest.approx(2.0)


def test_an_open_bowl_faces_the_way_it_bulges() -> None:
    tent = scene3d.pyramid()
    faces = [face for face, normal in zip(tent.face_list(), tent.face_normals, strict=True) if normal[1] > -0.5]
    hood = scene3d.Mesh(tent.vertices, faces)
    assert not hood.closed
    mended = hood.flip_normals().orient()
    assert (mended.face_normals[:, 1] > 0).all()


def test_given_vertex_normals_turn_with_their_faces() -> None:
    plane = scene3d.plane()
    up = np.tile([0.0, 1.0, 0.0], (len(plane.vertices), 1))
    lit = scene3d.Mesh(plane.vertices, plane.faces, vertex_normals=up)
    assert lit.vertex_normals is not None
    flipped = lit.flip_normals()
    assert flipped.vertex_normals is not None and np.allclose(flipped.vertex_normals, -up)
    backwards = scene3d.Mesh(plane.vertices, [plane.face_list()[0][::-1]], vertex_normals=up)
    turned = backwards.orient()
    assert turned.vertex_normals is not None
    assert np.allclose(np.sign(turned.vertex_normals[:, 1]), np.sign(turned.face_normals[0, 1]))


def test_smooth_shading_is_worked_out_again() -> None:
    ball = scene3d.sphere(1, segments=12, rings=6)
    flipped = ball.flip_normals()
    assert flipped.shading == "smooth" and flipped.vertex_normals is not None
    outward = np.einsum("ij,ij->i", flipped.vertex_normals, flipped.vertices)
    assert (outward < 0).all()


def test_copies_keep_name_material_colors_transform_and_anchor() -> None:
    shape = scene3d.box()
    cube = scene3d.Mesh(shape.vertices, shape.faces, name="crate", material="flat", face_colors=["red"] * 6)
    cube.translate(1, 2, 3)
    cube.anchor = "bottom"
    for made in (cube.flip_normals(), cube.orient()):
        assert made.name == "crate" and made.material is cube.material and made.t == cube.t
        assert made._anchor == "bottom" and made.face_colors is not None
        assert made is not cube


def test_edges_shared_by_three_faces_do_not_link_them() -> None:
    vertices = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1]]
    fins = scene3d.Mesh(vertices, [[0, 1, 2], [0, 1, 3], [1, 0, 4]])
    assert len(fins.orient().faces) == 3
