"""Vertex normals: given or worked out from the faces (smooth shading with a crease), turned, saved as a rule."""

from __future__ import annotations

import json
import re

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d
from tests.library.scene3d.formats.models import mesh, normals

ROUND = {"sphere": scene3d.sphere, "cylinder": scene3d.cylinder, "cone": scene3d.cone, "torus": scene3d.torus,
         "capsule": scene3d.capsule}


def _reopened(world: scene3d.Node) -> scene3d.Node:
    doc = svg.Document(120, 90)
    doc.add(scene3d.View3D(world, scene3d.PerspectiveCamera().orbit(azimuth=30, distance=6), width=120, height=90))
    return svg.Document.from_string(doc.to_string())[0].world


def test_given_normals_are_unit_length_and_read_only() -> None:
    tri = scene3d.Mesh(np.eye(3), [[0, 1, 2]], vertex_normals=[[0, 0, 2], [0, 3, 0], [1, 1, 1]])
    assert np.allclose(np.linalg.norm(tri.vertex_normals, axis=1), 1) and tri.shading == "smooth"
    with pytest.raises(ValueError):
        normals(tri)[0, 0] = 1


def test_wrong_normals_and_settings_raise() -> None:
    with pytest.raises(ValueError, match=r"one normal per vertex, shape \(3, 3\)"):
        scene3d.Mesh(np.eye(3), [[0, 1, 2]], vertex_normals=[[0, 0, 1]])
    with pytest.raises(ValueError, match="not both"):
        scene3d.Mesh(np.eye(3), [[0, 1, 2]], vertex_normals=np.eye(3), shading="smooth")
    with pytest.raises(ValueError, match="'flat', 'smooth'"):
        scene3d.Mesh(np.eye(3), [[0, 1, 2]], shading="round")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="crease"):
        scene3d.Mesh(np.eye(3), [[0, 1, 2]], shading="smooth", crease=200)


def test_flat_meshes_have_none() -> None:
    assert scene3d.box().vertex_normals is None and scene3d.pyramid().vertex_normals is None
    assert scene3d.box().shading == "flat"


def test_smooth_shading_splits_vertices_at_creases_only() -> None:
    cube = scene3d.box()
    sharp = scene3d.Mesh(cube.vertices, cube.faces, shading="smooth")
    assert len(sharp.vertices) == 24
    assert all(np.allclose(normals(sharp)[face], sharp.face_normals[number])
               for number, face in enumerate(sharp.face_list()))
    rounded = scene3d.Mesh(cube.vertices, cube.faces, shading="smooth", crease=100)
    assert len(rounded.vertices) == 8
    assert np.allclose(rounded.vertex_normals, cube.vertices / np.linalg.norm(cube.vertices, axis=1, keepdims=True))


def test_smoothing_its_own_result_changes_nothing() -> None:
    for shape in (*(make() for make in ROUND.values()), scene3d.Mesh(scene3d.box().vertices, scene3d.box().faces,
                                                                    shading="smooth", crease=5)):
        again = scene3d.Mesh(shape.vertices, shape.face_list(), shading="smooth", crease=shape.crease)
        assert np.array_equal(again.vertices, shape.vertices) and np.array_equal(again.vertex_normals, shape.vertex_normals)


def test_faces_turning_by_exactly_the_crease_stay_smooth() -> None:
    can = scene3d.cylinder(segments=12)
    assert len(can.vertices) == 48


def test_transformed_turns_given_normals_by_the_inverse_transpose() -> None:
    slope = scene3d.Mesh([[0, 0, 0], [1, -1, 0], [0, 0, 1]], [[0, 1, 2]], vertex_normals=[[1, 1, 0]] * 3)
    stretched = slope.transformed(svg.Matrix3D.scale(2, 1, 1))
    edge = stretched.vertices[1] - stretched.vertices[0]
    assert np.allclose(stretched.vertex_normals @ edge, 0)
    assert np.allclose(normals(stretched)[0], np.array([1, 2, 0]) / np.sqrt(5))


def test_transformed_works_smooth_normals_out_again() -> None:
    ball = scene3d.sphere(segments=8, rings=4)
    flat = ball.transformed(svg.Matrix3D.scale(2, 1, 1))
    assert flat.shading == "smooth" and flat._derived
    expected = scene3d.Mesh(flat.vertices, flat.face_list(), shading="smooth")
    assert np.array_equal(flat.vertex_normals, expected.vertex_normals)


def test_mirrored_normals_still_point_out() -> None:
    ball = scene3d.sphere(segments=8, rings=4).transformed(svg.Matrix3D.scale(-1, 1, 1))
    assert (np.einsum("ij,ij->i", ball.vertex_normals, ball.vertices) > 0).all()


@pytest.mark.parametrize("name", list(ROUND))
def test_round_primitives_have_outward_unit_normals(name: str) -> None:
    shape = ROUND[name]()
    given = normals(shape)
    assert shape.shading == "smooth" and given.shape == shape.vertices.shape
    assert np.allclose(np.linalg.norm(given, axis=1), 1)
    corners = given[shape.faces].mean(axis=1)
    assert (np.einsum("ij,ij->i", corners, shape.face_normals) > 0).all()


def test_the_round_side_and_flat_ends_of_a_cylinder() -> None:
    can = scene3d.cylinder(1, 2, segments=32)
    caps, side = can.face_list()[:2], can.face_list()[2:]
    assert all(np.allclose(normals(can)[face], can.face_normals[number]) for number, face in enumerate(caps))
    for face in side:
        radial = can.vertices[face] * (1, 0, 1)
        assert np.allclose(normals(can)[face], radial / np.linalg.norm(radial, axis=1, keepdims=True))


def test_a_saved_view_keeps_the_rule_not_the_normals() -> None:
    world = scene3d.World()
    world.add(scene3d.sphere(name="ball", segments=8, rings=4))
    world.add(scene3d.Mesh(scene3d.box().vertices, scene3d.box().faces, shading="smooth", crease=100, name="soft"))
    doc = svg.Document(120, 90)
    doc.add(scene3d.View3D(world, scene3d.PerspectiveCamera().orbit(azimuth=30, distance=6), width=120, height=90))
    found = re.search(r'svgwriter:params="([^"]*)"', doc.to_string())
    assert found is not None
    params = json.loads(found.group(1).replace("&quot;", '"'))
    assert "vertex_normals" not in json.dumps(params)
    opened = _reopened(world)
    for name in ("ball", "soft"):
        assert np.array_equal(normals(opened[name]), normals(world[name]))
        assert mesh(opened[name]).crease == mesh(world[name]).crease


def test_a_saved_view_keeps_given_normals_to_the_last_digit() -> None:
    world = scene3d.World()
    world.add(scene3d.Mesh(np.eye(3), [[0, 1, 2]], vertex_normals=[[0.1, 0.2, 0.9], [0, 0, 1], [0, 0.3, 0.7]], name="t"))
    assert np.array_equal(normals(_reopened(world)["t"]), normals(world["t"]))
