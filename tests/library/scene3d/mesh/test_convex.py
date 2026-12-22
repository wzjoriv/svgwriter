"""Faces that are not convex cut into convex pieces: the pieces cover the face exactly."""

import numpy as np
import pytest

from svgwriter import scene3d
from svgwriter._internal._typography._bundled import BUNDLED_FAMILY as FONT
from svgwriter.library.scene3d._outlines import caps, nest
from svgwriter.library.scene3d.mesh._convex import convex_pieces, flat_corners

pytestmark = pytest.mark.pure


def _area(points: np.ndarray) -> float:
    x, y = points[:, 0], points[:, 1]
    return float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum() / 2)


def _turns_left(points: np.ndarray) -> bool:
    before = points - np.roll(points, 1, axis=0)
    after = np.roll(points, -1, axis=0) - points
    return bool((before[:, 0] * after[:, 1] - before[:, 1] * after[:, 0] >= -1e-12).all())


@pytest.mark.parametrize("content", ["3", "e", "B", "%", "@", "W"])
def test_letter_faces_become_convex_pieces_of_the_same_area(content: str) -> None:
    pytest.importorskip("skia", reason="letter outlines need skia")
    word = scene3d.text(content, size=1.5, font_family=FONT)
    for face in word.face_list()[:2]:
        corners = word.vertices[face]
        flat = flat_corners(corners)
        pieces = convex_pieces(corners)
        assert pieces is not None
        assert all(_turns_left(flat[piece]) for piece in pieces)
        assert sum(_area(flat[piece]) for piece in pieces) == pytest.approx(_area(flat), rel=1e-9)


def test_convex_faces_stay_whole_and_backs_read_from_their_front() -> None:
    square = np.array([[0.0, 0, 0], [0, 1, 0], [1, 1, 0], [1, 0, 0]])
    assert convex_pieces(square) is None
    assert _area(flat_corners(square)) > 0
    assert scene3d.box()._convex_split() is None and scene3d.sphere()._convex_split() is None


def test_holes_nest_and_join_their_piece() -> None:
    square = np.array([[0.0, 0], [6, 0], [6, 6], [0, 6]])
    holes = [square / 6 + (1, 1), square / 6 + (4, 4)]
    island = square / 12 + (4.2, 4.2)
    pieces = nest([square[::-1], *holes, island])
    assert [(len(outer), len(inner)) for outer, inner in pieces] == [(4, 2), (4, 0)]
    assert _area(pieces[0][0]) > 0 and all(_area(hole) < 0 for hole in pieces[0][1])
    points = np.concatenate([pieces[0][0], *pieces[0][1]])
    loop = caps(points, np.arange(4), [np.arange(4, 8), np.arange(8, 12)])
    assert len(loop) == 4 + 2 * (4 + 2) and set(loop) == set(range(12))
    assert _area(points[loop]) == pytest.approx(36 - 2)
