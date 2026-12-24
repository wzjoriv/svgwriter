"""Edge lines in views (silhouette, crease, all, hidden dashed) and outlines of what a view shows."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d
from svgwriter.library.scene3d.render.edges import edge_parts


def _camera() -> scene3d.Camera:
    return scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=5)


def test_a_box_shows_nine_edges_and_hides_three() -> None:
    parts = edge_parts(scene3d.box(), _camera(), 200, 200, edges="crease", crease=30, hidden="dashed")
    assert len(parts.visible) == 9 and len(parts.hidden) == 3
    outline = edge_parts(scene3d.box(), _camera(), 200, 200, edges="silhouette", crease=30, hidden=None)
    assert len(outline.visible) == 6 and len(outline.hidden) == 0


def test_the_crease_angle_picks_folds() -> None:
    ball = scene3d.sphere(segments=16, rings=8)
    folds = edge_parts(ball, _camera(), 200, 200, edges="crease", crease=10, hidden=None)
    smooth = edge_parts(ball, _camera(), 200, 200, edges="crease", crease=60, hidden=None)
    outline = edge_parts(ball, _camera(), 200, 200, edges="silhouette", crease=60, hidden=None)
    assert len(folds.visible) > len(smooth.visible) == len(outline.visible) > 0


def test_a_box_in_front_hides_part_of_an_edge_behind_it() -> None:
    world = scene3d.World()
    world.add(scene3d.box(4, 1, 0.2)).translate(0, 0, -2)
    world.add(scene3d.box(1, 2, 0.2)).translate(0, 0, 0)
    front = scene3d.OrthographicCamera(height=6)
    parts = edge_parts(world, front, 300, 300, edges="silhouette", crease=30, hidden="dashed")
    hidden_length = np.linalg.norm(parts.hidden[:, 1] - parts.hidden[:, 0], axis=1).sum()
    unit = 300 / 6
    assert hidden_length == pytest.approx(2 * unit, rel=1e-6)
    visible_length = np.linalg.norm(parts.visible[:, 1] - parts.visible[:, 0], axis=1).sum()
    assert visible_length == pytest.approx((2 * 3 + 2 * 1) * unit + (2 * 1 + 2 * 2) * unit, rel=1e-6)


def test_seams_of_extruded_holes_are_not_edges() -> None:
    frame = scene3d.extrude("M0 0 H4 V4 H0 Z M1 1 H3 V3 H1 Z", 0.5).translate(-2, 2, 0)
    parts = edge_parts(frame, scene3d.OrthographicCamera(height=6), 300, 300, edges="all", crease=30, hidden=None)
    assert len(parts.visible) == 8


def test_view_edges_group_paints_over_the_faces_and_saves() -> None:
    world = scene3d.World()
    world.add(scene3d.box())
    view = scene3d.View3D(world, _camera(), width=200, height=150, edges="crease", hidden_edges="dashed")
    assert view.children[-1] is view.edges and view.edges is not None
    hidden, shown = list(view.edges)
    assert hidden.stroke_dasharray == "3 2" and hidden.opacity == pytest.approx(0.45) and shown.stroke_dasharray is None
    assert view.edges.fill == "none" and len(view.faces) == 3
    params = view.to_params()
    assert params is not None and params["edges"] == "crease" and params["hidden_edges"] == "dashed"
    again = scene3d.View3D.from_params(params)
    assert again.to_string() == view.to_string()
    plain = scene3d.View3D(world, _camera(), width=200, height=150)
    assert "edges" not in (plain.to_params() or {}) and plain.edges is None


def test_edge_options_are_checked() -> None:
    with pytest.raises(ValueError, match="edges is one of"):
        scene3d.View3D(scene3d.box(), _camera(), edges="outline")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="hidden_edges is one of"):
        scene3d.View3D(scene3d.box(), _camera(), edges="all", hidden_edges="dotted")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="crease is an angle"):
        scene3d.View3D(scene3d.box(), _camera(), edges="crease", crease=200)


def test_glass_does_not_hide_edges_behind_it() -> None:
    world = scene3d.World()
    world.add(scene3d.box(material="glass")).translate(0, 0, 1)
    world.add(scene3d.box(0.5, 0.5, 0.5)).translate(0, 0, -1)
    parts = edge_parts(world, scene3d.OrthographicCamera(height=4), 200, 200, edges="silhouette", crease=30,
                       hidden="dashed")
    assert len(parts.hidden) == 0


def test_silhouette_is_the_outline_the_view_shows() -> None:
    world = scene3d.World()
    crate = world.add(scene3d.box(2, 2, 2))
    world.add(scene3d.sphere(0.5)).translate(3, 0, 0)
    view = scene3d.View3D(world, scene3d.OrthographicCamera(height=10), width=100, height=100).translate(10, 20)
    assert view.silhouette(crate).bbox == pytest.approx((50, 60, 20, 20))
    both = view.silhouette()
    assert both.bbox is not None and both.bbox.width > 20 and len(both.d.subpaths()) == 2
    assert str(view.silhouette(world.add(scene3d.Group3D())).d) == ""
    with pytest.raises(ValueError, match="not in the view's world"):
        view.silhouette(scene3d.box())
    wall = world.add(scene3d.plane(100, 100)).rotate_x(90).translate(0, 0, -3)
    assert view.silhouette(wall).bbox == pytest.approx((10, 20, 100, 100))
    sticker = svg.Document(100, 100)
    sticker.add(view)
    sticker.add(view.silhouette(crate).update(fill="none", stroke="red"))
    assert "stroke=\"red\"" in sticker.to_string()


def test_edge_lines_follow_the_document_theme_unless_restyled() -> None:
    dark, light = svg.themes.default.dark.palette["foreground"].hex.lower(), svg.themes.default.palette["foreground"].hex.lower()
    doc = svg.Document(100, 100, color_scheme="dark")
    view = doc.add(scene3d.View3D(scene3d.box(material=scene3d.Flat("background")), _camera(), width=100, height=100,
                                  edges="crease"))
    written = doc.to_string().lower()
    assert f'stroke="{dark}"' in written and f'stroke="{light}"' not in written
    assert view.edges is not None
    view.edges.stroke = "navy"
    assert 'stroke="navy"' in doc.to_string()


def test_edge_lines_draw_as_paths_over_a_raster_view_and_survive_its_redraw() -> None:
    dark = svg.themes.default.dark.palette["foreground"].hex.lower()
    doc = svg.Document(100, 100, color_scheme="dark")
    view = doc.add(scene3d.View3D(scene3d.box(material=scene3d.Lambert("accent")), _camera(), width=100, height=100,
                                  renderer="raster", dpi=48, edges="crease", hidden_edges="dashed"))
    assert view.edges is not None and view.children[-1] is view.edges
    assert any(isinstance(child, svg.Image) for child in view.children)
    written = doc.to_string().lower()
    assert f'stroke="{dark}"' in written and 'stroke-dasharray="3 2"' in written
    assert view.children[-1] is view.edges and written.rindex("<image") < written.rindex("stroke-dasharray")
