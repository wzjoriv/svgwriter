"""3D transforms of flat elements: Matrix3D, the element methods, projection, export and animation."""

from __future__ import annotations

import math
import warnings

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._projection import needed_splits, project_data
from svgwriter._internal._render._perspective import bake, warp_image
from svgwriter.model.transform import Matrix3D


def _close(a: object, b: object, tol: float = 1e-9) -> bool:
    return bool(np.allclose(np.asarray(a, dtype=float), np.asarray(b, dtype=float), atol=tol))


# Matrix3D ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("make", [
    lambda: Matrix3D.rotate_x(33), lambda: Matrix3D.rotate_y(-71), lambda: Matrix3D.rotate_z(12),
    lambda: Matrix3D.rotate_3d(1, 2, 3, 40), lambda: Matrix3D.translate(1, 2, 3), lambda: Matrix3D.scale(2, 3, 4),
    lambda: Matrix3D.perspective(250) @ Matrix3D.rotate_y(30),
])
def test_inverse_round_trips(make) -> None:
    m = make()
    assert (m @ m.inverse()).is_identity


def test_rotations_follow_css() -> None:
    # CSS rotateY(a) sends +x to (cos a, 0, -sin a): the right side moves away from the viewer
    m = np.asarray(Matrix3D.rotate_y(90))
    assert _close(m @ [1, 0, 0, 1], [0, 0, -1, 1])
    m = np.asarray(Matrix3D.rotate_x(90))
    assert _close(m @ [0, 1, 0, 1], [0, 0, 1, 1])  # +y (down) towards the viewer: the top tips away
    assert _close(Matrix3D.rotate_z(90).to_matrix(), svg.Matrix.rotate(90))


def test_rotate_3d_axis_matches_named_axes() -> None:
    assert _close(Matrix3D.rotate_3d(0, 2, 0, 25), Matrix3D.rotate_y(25))
    with pytest.raises(ValueError):
        Matrix3D.rotate_3d(0, 0, 0, 10)


def test_perspective_matches_css() -> None:
    p = Matrix3D.perspective(100)
    assert np.asarray(p)[3, 2] == pytest.approx(-0.01)
    # a point 50 units towards the viewer with the eye 100 away doubles in size
    assert (p @ Matrix3D.translate(0, 0, 50)).map(10, 10) == (20.0, 20.0)
    with pytest.raises(ValueError):
        Matrix3D.perspective(0)


def test_affine_flattening_and_linearisation() -> None:
    m = Matrix3D.rotate_x(40) @ Matrix3D.rotate_y(25)
    assert m.is_affine
    flat = m.to_matrix()
    for point in [(3, 4), (-7, 2)]:
        assert _close(flat.map(*point), m.map(*point))
    projective = Matrix3D.perspective(80) @ m
    assert not projective.is_affine
    with pytest.raises(ValueError):
        projective.to_matrix()
    local = projective.affine_at(5, 5)
    assert _close(local.map(5, 5), projective.map(5, 5))
    step = 1e-4
    assert _close((local.map(5 + step, 5) - local.map(5, 5)), projective.map(5 + step, 5) - projective.map(5, 5), 1e-8)


def test_matrix3d_text_and_arrays() -> None:
    m = Matrix3D.translate(1, 2, 3)
    assert str(m).startswith("matrix3d(1,0,0,0,0,1,0,0,0,0,1,0,1,2,3,1")
    assert Matrix3D.from_array(np.asarray(m)) == m
    assert Matrix3D.from_matrix(svg.Matrix.translate(4, 5)) @ Matrix3D() == Matrix3D.translate(4, 5)
    with pytest.raises(ValueError):
        Matrix3D((1, 2, 3))
    assert m.map([[0, 0], [1, 1]]).shape == (2, 2)


# element methods --------------------------------------------------------------------------------


def test_orthographic_turns_are_exact_affine() -> None:
    r = svg.rect(0, 0, 10, 10).rotate_y(60)
    assert r.matrix == svg.Matrix(0.5, 0, 0, 1, 2.5, 0)
    assert r.bbox == svg.BBox(2.5, 0, 5, 10)
    assert 'transform="' in str(r) and "<path" not in svg.Document(20, 20).add(r).root.to_string()


def test_depth_survives_later_turns() -> None:
    # a 2D-flattened rotate_x then rotate_y would lose the depth rotate_x made; 3D keeps it
    r = svg.rect(-5, -5, 10, 10).rotate_x(90, about=(0, 0)).rotate_y(90, about=(0, 0))
    expected = Matrix3D.rotate_y(90) @ Matrix3D.rotate_x(90)
    assert _close(r.matrix_3d, expected)
    assert _close(r.matrix_3d.map(0, 5), (5.0, 0.0))


def test_2d_moves_compose_with_3d() -> None:
    r = svg.rect(0, 0, 10, 10).rotate_y(30).translate(5, 0).scale(2, about=(0, 0))
    expected = (Matrix3D.scale(2) @ Matrix3D.translate(5, 0)
                @ Matrix3D.translate(5, 5) @ Matrix3D.rotate_y(30) @ Matrix3D.translate(-5, -5))
    assert _close(r.matrix_3d, expected)
    assert r.matrix == expected.to_matrix()


def test_local_frame_and_pivots() -> None:
    a = svg.rect(0, 0, 10, 10).translate(10, 0).rotate_y(40, local=True)
    b = svg.rect(0, 0, 10, 10).rotate_y(40).translate(10, 0)
    assert _close(a.matrix_3d, b.matrix_3d)
    edge = svg.rect(0, 0, 10, 10).rotate_y(80, about="left")
    assert edge.bbox.x == pytest.approx(0.0)


def test_z_moves_and_depth_scale() -> None:
    near = svg.rect(0, 0, 10, 10).translate_z(50).perspective(100, about=(0, 0))
    assert near.bbox == svg.BBox(0, 0, 20, 20)
    assert svg.rect(0, 0, 2, 2).translate_3d(5, 5, 9).bbox == svg.BBox(5, 5, 2, 2)
    assert svg.rect(0, 0, 10, 10).rotate_y(90).scale_z(2).rotate_y(-90).bbox.width == pytest.approx(20)
    assert svg.rect(0, 0, 10, 10).scale_3d(2, 1, 5, about=(0, 0)).bbox == svg.BBox(0, 0, 20, 10)


def test_rotate_z_is_rotate() -> None:
    assert svg.rect(0, 0, 4, 2).rotate_z(30).matrix == svg.rect(0, 0, 4, 2).rotate(30).matrix
    assert _close(svg.rect(0, 0, 4, 2).rotate_x(10).rotate_z(30).matrix_3d,
                  svg.rect(0, 0, 4, 2).rotate_x(10).rotate(30).matrix_3d)


def test_matrix_3d_property_apply_and_reset() -> None:
    m = Matrix3D.rotate_x(20)
    r = svg.rect(0, 0, 4, 4)
    r.matrix_3d = m
    assert r.matrix_3d == m
    s = svg.rect(0, 0, 4, 4).apply(m)
    assert s.matrix_3d == m
    assert (m @ svg.rect(0, 0, 4, 4)).matrix_3d == m
    r.reset()
    assert r.matrix.is_identity and r.matrix_3d.is_identity
    r.matrix_3d = svg.Matrix.translate(1, 1)
    assert r.matrix == svg.Matrix.translate(1, 1)
    with pytest.raises(TypeError):
        r.matrix_3d = "rotateX(20deg)"  # type: ignore[assignment]


def test_clone_keeps_3d() -> None:
    card = svg.rect(0, 0, 10, 10).rotate_y(30).perspective(90)
    assert card.clone().matrix_3d == card.matrix_3d


def test_perspective_bbox_encloses_projection() -> None:
    card = svg.circle(50, 50, 40).rotate_y(50).perspective(150)
    box, exact = card.bbox, card.outline().bbox
    assert box.x <= exact.x + 1e-6 and box.y <= exact.y + 1e-6
    assert box.x + box.width >= exact.x + exact.width - 1e-6


# projection -------------------------------------------------------------------------------------


def test_lines_project_exactly() -> None:
    h = (Matrix3D.perspective(120) @ Matrix3D.rotate_y(40)).homography
    data = project_data(svg.PathData("M0 0 L30 0 L30 20 Z"), h)
    m = Matrix3D.perspective(120) @ Matrix3D.rotate_y(40)
    points = [m.map(0, 0), m.map(30, 0), m.map(30, 20)]
    got = [(c.x, c.y) for c in data if hasattr(c, "x")]
    assert _close(got[:3], points, 1e-5)


def test_curves_stay_within_tolerance() -> None:
    m = Matrix3D.perspective(150) @ Matrix3D.translate(50, 50) @ Matrix3D.rotate_y(55) @ Matrix3D.translate(-50, -50)
    circle = svg.circle(50, 50, 40)
    projected = svg.path(project_data(circle.local_outline(), m.homography))
    angles = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    truth = m.map(np.column_stack([50 + 40 * np.cos(angles), 50 + 40 * np.sin(angles)]))
    samples = projected.sample(2000)
    gaps = [np.min(np.hypot(*(samples - p).T)) for p in truth]
    assert max(gaps) < 0.05
    assert sum(needed_splits(circle.local_outline(), m.homography)) > 4


def test_fixed_splits_give_one_structure() -> None:
    data = svg.circle(0, 0, 10).local_outline()
    fixed = [3] * len(needed_splits(data, np.eye(3)))
    a = project_data(data, (Matrix3D.perspective(40) @ Matrix3D.rotate_y(10)).homography, fixed)
    b = project_data(data, (Matrix3D.perspective(40) @ Matrix3D.rotate_y(70)).homography, fixed)
    assert [type(c) for c in a] == [type(c) for c in b]


def test_bake_text_group_and_image() -> None:
    group = svg.group(svg.rect(0, 0, 40, 30, fill="red", stroke="black", stroke_width=2),
                      svg.text("Hi", x=5, y=20, font_size=12)).rotate_y(30).perspective(100)
    baked = bake(group)
    assert baked.tag == "g" and [c.tag for c in baked.children] == ["path", "path"]
    assert baked.children[0].get("fill") == "red"
    assert 0 < float(baked.children[0].get("stroke-width")) < 2.5
    image = svg.Image(np.ones((4, 4, 3)), 0, 0, 40, 40)
    warped = warp_image(image, (Matrix3D.perspective(60) @ Matrix3D.rotate_x(40)).homography)
    assert warped is not None and warped.shape[0] > 4
    rgba = warped.rgba()
    assert rgba[1, -2, 3] < 0.5 < rgba[-2, -2, 3]  # the far (top) edge is narrower than the near one


def test_backface_hidden() -> None:
    card = svg.rect(0, 0, 4, 4).rotate_y(120)
    card.backface_visible = False
    doc = svg.Document(10, 10)
    doc.add(card)
    assert "<rect" not in doc.to_string()
    card.backface_visible = True
    assert "<rect" in doc.to_string()


# output -----------------------------------------------------------------------------------------


@pytest.fixture
def scene() -> svg.Document:
    doc = svg.Document(120, 80)
    doc.add(svg.rect(10, 10, 100, 60, fill="#2060c0").rotate_y(50).perspective(150))
    return doc


def test_svg_output_keeps_intent(scene: svg.Document) -> None:
    text = scene.to_string()
    assert "data-transform-3d=\"matrix3d(" in text and "<path" in text and "<rect" not in text
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # a plain SVG 2 data attribute: no component warning
        reopened = svg.Document.from_string(text)
    assert reopened.root.children[0].get("data-transform-3d").startswith("matrix3d(")


def _pixels(doc: svg.Document) -> np.ndarray:
    return np.asarray(doc.rasterize(), dtype=float)


def test_png_matches_baked_svg(scene: svg.Document) -> None:
    direct = _pixels(scene)
    assert np.abs(direct - _pixels(svg.Document.from_string(scene.to_string()))).mean() < 0.01
    flat = svg.Document(120, 80)
    flat.add(svg.rect(10, 10, 100, 60, fill="#2060c0"))
    assert np.abs(direct - _pixels(flat)).mean() > 0.01  # the projection shows


@pytest.mark.parametrize("fmt", ["pdf", "pptx"])
def test_vector_exports_draw_the_projection(scene: svg.Document, fmt: str, tmp_path) -> None:
    path = tmp_path / f"scene.{fmt}"
    scene.save(path)
    reopened = svg.Document.open(path)
    reopened = reopened[0] if isinstance(reopened, list) else reopened
    assert np.abs(_pixels(scene) - _pixels(reopened)).mean() < 0.03


# animation --------------------------------------------------------------------------------------


def test_animation_plays_exactly() -> None:
    doc = svg.Document(40, 40)
    card = doc.add(svg.rect(10, 10, 20, 20))
    card.animate.rotate_y(60, 2)
    assert doc.at(0).root.children[0].bbox.width == pytest.approx(20)
    assert doc.at(1).root.children[0].bbox.width == pytest.approx(20 * math.cos(math.radians(30)))
    assert doc.at(5).root.children[0].bbox.width == pytest.approx(10)
    assert card.matrix_3d.is_identity  # the element itself is unchanged


def test_affine_animation_written_as_transform_steps(tmp_path) -> None:
    doc = svg.Document(40, 40)
    card = doc.add(svg.rect(10, 10, 20, 20, id="card"))
    card.animate.rotate_x(180, 1)
    text = doc.to_string()
    assert 'type="scale"' in text and 'additive="sum"' in text and 'id="card"' in text
    reopened = svg.Document.open(_saved(doc, tmp_path))
    assert reopened.at(0.5).root.find("rect").bbox.height == pytest.approx(0, abs=0.5)


def test_perspective_animation_written_as_outlines(tmp_path) -> None:
    doc = svg.Document(60, 60)
    card = doc.add(svg.rect(10, 10, 40, 40).perspective(100))
    card.animate.rotate_y(70, 1)
    text = doc.to_string()
    assert 'attributeName="d"' in text
    reopened = svg.Document.open(_saved(doc, tmp_path))
    live = doc.at(0.5).rasterize()
    replayed = reopened.at(0.5).rasterize()
    assert np.abs(np.asarray(live, dtype=float) - np.asarray(replayed, dtype=float)).mean() < 0.02


def test_flip_card_visibility() -> None:
    doc = svg.Document(60, 60)
    front = svg.rect(0, 0, 40, 40, fill="blue")
    back = svg.rect(0, 0, 40, 40, fill="red").rotate_y(180)
    front.backface_visible = back.backface_visible = False
    card = doc.add(svg.group(back, front).translate(10, 10).perspective(120))
    card.animate.rotate_y(180, 2)
    assert "blue" in doc.at(0.2).to_string() and "red" not in doc.at(0.2).to_string()
    assert "blue" not in doc.at(1.8).to_string() and "red" in doc.at(1.8).to_string()
    assert 'attributeName="visibility"' in doc.to_string()


def test_infinite_repeat_needs_shared_timing() -> None:
    card = svg.rect(0, 0, 10, 10)
    card.animate.rotate_y(180, 2, repeat="indefinite")
    with pytest.raises(ValueError):
        card.animate.rotate_x(30, 1)


def test_animation_counts_in_duration() -> None:
    from svgwriter.motion.video import animation_duration

    doc = svg.Document(20, 20)
    doc.add(svg.rect(0, 0, 10, 10)).animate.translate_z(30, 1.5, begin=0.5)
    assert animation_duration(doc) == pytest.approx(2.0)


def _saved(doc: svg.Document, folder) -> str:
    path = folder / "anim.svg"
    doc.save(path)
    return str(path)
