"""Meshes whose faces have different numbers of corners."""

from typing import Literal

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d

CORNERS = [[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0], [1, 3, 0]]
FACES = [[0, 1, 2, 3], [3, 2, 4]]


def _camera() -> scene3d.PerspectiveCamera:
    return scene3d.PerspectiveCamera().orbit(distance=8, target=(1, 1.5, 0))


def test_mixed_faces_keep_their_own_corners() -> None:
    mesh = scene3d.Mesh(CORNERS, FACES)
    assert mesh.faces.tolist() == [[0, 1, 2, 3], [3, 2, 4, 4]]
    assert mesh.face_sizes.tolist() == [4, 3] and mesh.face_list() == FACES
    assert mesh.face_normals.tolist() == [[0.0, 0.0, 1.0], [0.0, 0.0, 1.0]]


@pytest.mark.parametrize("visibility", ["exact", "sort"])
def test_mixed_faces_draw_each_face_with_its_corners(visibility: Literal["exact", "sort"]) -> None:
    view = scene3d.View3D(scene3d.Mesh(CORNERS, FACES, face_colors=["red", "blue"]), _camera(),
                          visibility=visibility)
    assert sorted(str(face.d).count("L") + 1 for face in view.faces) == [3, 4]


def test_uniform_faces_report_their_size() -> None:
    assert scene3d.box().face_sizes.tolist() == [4] * 6
    assert scene3d.Mesh(CORNERS, [[0, 1, 2], [0, 2, 3]]).face_list() == [[0, 1, 2], [0, 2, 3]]


def test_faces_need_three_corners() -> None:
    with pytest.raises(ValueError, match="at least 3 corners"):
        scene3d.Mesh(CORNERS, [[0, 1, 2, 3], [0, 1]])
    with pytest.raises(ValueError, match="name vertices"):
        scene3d.Mesh(CORNERS, [[0, 1, 2, 3], [0, 1, 9]])


def test_mirroring_turns_each_face_by_its_own_corners() -> None:
    mirrored = scene3d.Mesh(CORNERS, FACES).transformed(svg.Matrix3D.scale(-1, 1, 1))
    assert mirrored.face_list() == [[3, 2, 1, 0], [4, 2, 3]]
    assert np.allclose(mirrored.face_normals[:, 2], 1.0)


def test_mixed_faces_and_face_colors_survive_saving(tmp_path) -> None:
    doc = svg.Document(200, 150)
    doc.add(scene3d.View3D(scene3d.Mesh(CORNERS, FACES, face_colors=["red", "blue"]), _camera(),
                           width=200, height=150))
    doc.save(tmp_path / "house.svg")
    view = svg.Document.open(tmp_path / "house.svg")[0]
    assert isinstance(view, scene3d.View3D) and isinstance(view.world, scene3d.Mesh)
    assert view.world.face_colors is not None
    assert view.world.face_list() == FACES and view.world.face_colors.tolist() == [[1, 0, 0], [0, 0, 1]]
    assert view.to_string() == doc[0].to_string()
