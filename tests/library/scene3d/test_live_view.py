"""A View3D draws when it is first needed and again after its world, camera or materials change."""

import warnings

import pytest

import svgwriter as svg
from svgwriter import scene3d

SIZE = 120.0


def _camera() -> scene3d.PerspectiveCamera:
    return scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=6)


def _scene() -> tuple[scene3d.World, scene3d.Mesh, svg.Document, scene3d.View3D]:
    world = scene3d.World(ground=0)
    crate = world.add(scene3d.box(material=scene3d.Lambert("tomato"))).translate(0, 0.5, 0)
    doc = svg.Document(SIZE, SIZE)
    view = doc.add(scene3d.View3D(world, _camera(), width=SIZE, height=SIZE))
    return world, crate, doc, view


def _counting() -> list[int]:
    """Register a renderer ``zz-count`` that draws one rectangle and counts its calls."""
    calls: list[int] = []

    def draw(job: scene3d.renderers.RenderJob) -> scene3d.renderers.RenderResult:
        calls.append(len(job.world.children))
        return scene3d.renderers.RenderResult([svg.rect(0, 0, job.width, job.height)])

    svg.registry.renderer3d(draw, name="zz-count")
    return calls


def test_a_view_is_drawn_when_first_read_not_when_made() -> None:
    calls = _counting()
    try:
        world = scene3d.World()
        view = scene3d.View3D(world, _camera(), renderer="zz-count")
        world.add(scene3d.box())
        assert calls == []
        assert len(view) == 1 and calls == [1]
    finally:
        svg.registry.renderer3d.unregister("zz-count")


def test_an_unchanged_world_is_drawn_once() -> None:
    _, _, doc, view = _scene()
    drawn = list(view.faces)
    first = doc.to_string()
    doc.add(svg.text("label").below(view))
    assert doc.to_string() != first
    assert all(now is before for now, before in zip(view.faces, drawn, strict=True))


@pytest.mark.parametrize("change", ["move", "hide", "add", "remove", "material", "camera", "ground", "background"])
def test_changes_after_the_view_is_made_show_when_written(change: str) -> None:
    world, crate, doc, view = _scene()
    before = doc.to_string()
    if change == "move":
        crate.rotate_y(20)
    elif change == "hide":
        crate.visible = False
    elif change == "add":
        world.add(scene3d.sphere(0.4)).above(crate)
    elif change == "remove":
        world.remove(crate)
    elif change == "material":
        crate.material.color = "navy"
    elif change == "camera":
        view.camera.orbit(azimuth=80)
    elif change == "ground":
        world.ground = None
    else:
        world.background = "white"
    after = doc.to_string()
    assert after != before
    assert doc.to_string() == after


def test_putting_the_world_back_draws_it_as_before() -> None:
    _, crate, doc, _ = _scene()
    before = doc.to_string()
    crate.visible = False
    assert doc.to_string() != before
    crate.visible = True
    assert doc.to_string() == before


def test_measures_follow_the_world() -> None:
    world, crate, _, view = _scene()
    narrow = view.bbox.width
    world.add(scene3d.box()).right_of(crate, gap=1)
    assert view.bbox.width > narrow


def test_edits_to_the_faces_last_until_the_world_changes() -> None:
    _, crate, doc, view = _scene()
    view.faces[0].fill = "lime"
    with pytest.warns(svg.errors.ComponentWarning, match="saved as plain SVG"):
        assert "lime" in doc.to_string()
    crate.rotate_y(10)
    with pytest.warns(svg.errors.ComponentWarning, match="replaces those edits"):
        assert "lime" not in doc.to_string()


def test_a_view_in_a_dark_document_tells_its_theme_repaint_from_an_edit() -> None:
    doc = svg.Document(SIZE, SIZE, color_scheme="dark")
    view = doc.add(scene3d.View3D(scene3d.box(material=scene3d.Flat("background")), _camera(), width=SIZE,
                                  height=SIZE))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        doc.to_string()
        doc.to_string()
    view.faces[0].fill = "lime"
    with pytest.warns(svg.errors.ComponentWarning, match="saved as plain SVG"):
        assert "lime" in doc.to_string()


def test_a_redraw_that_drops_edits_warns_once() -> None:
    _, crate, _, view = _scene()
    view.faces[0].fill = "lime"
    crate.rotate_y(10)
    with pytest.warns(svg.errors.ComponentWarning, match=r"view\.plain\(\)"):
        _ = view.bbox
    crate.rotate_y(10)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _ = view.bbox


def test_a_redraw_after_no_edits_does_not_warn() -> None:
    _, crate, doc, view = _scene()
    doc.to_string()
    crate.rotate_y(10)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        doc.to_string()
        _ = view.faces


def test_a_plain_copy_keeps_its_edits_when_the_world_changes() -> None:
    _, crate, _, view = _scene()
    view.faces[0].fill = "lime"
    frozen = view.plain()
    crate.rotate_y(10)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", svg.errors.ComponentWarning)
        _ = view.faces
    assert type(frozen) is svg.Group and "lime" in frozen.to_string()


def test_restyled_edge_lines_are_no_edit_and_keep_their_style_across_redraws() -> None:
    world, crate, doc, _ = _scene()
    view = doc.add(scene3d.View3D(world, _camera(), width=SIZE, height=SIZE, edges="crease"))
    assert view.edges is not None
    view.edges.stroke = "navy"
    view.edges.stroke_width = 3
    crate.rotate_y(10)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        written = doc.to_string()
    assert 'stroke="navy"' in written and view.edges.stroke_width == 3


def test_a_copy_of_restyled_edge_lines_is_no_edit_either() -> None:
    world, _, _, _ = _scene()
    view = scene3d.View3D(world, _camera(), width=SIZE, height=SIZE, edges="crease")
    assert view.edges is not None
    view.edges.stroke = "navy"
    copy = view.clone()
    assert copy.edges is not None
    copy.edges.stroke = "teal"
    world.add(scene3d.sphere()).translate(2, 0, 0)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _ = view.faces


def test_fit_frames_the_world_again_and_keeps_later_camera_moves_until_then() -> None:
    world, crate, _, _ = _scene()
    camera = _camera()
    view = scene3d.View3D(world, camera, width=SIZE, height=SIZE, fit=True)
    camera.orbit(azimuth=60)
    turned = camera.position
    _ = view.faces
    assert camera.position == turned
    world.add(scene3d.box()).right_of(crate, gap=3)
    assert view.fit() is view
    assert camera.position != turned
    assert len(view.faces) > 3


def test_fit_takes_the_nodes_to_frame() -> None:
    world, crate, _, _ = _scene()
    far = world.add(scene3d.sphere()).translate(8, 0, 0)
    view = scene3d.View3D(world, _camera(), width=SIZE, height=SIZE).fit(far)
    middle = view.project(far.world_bbox.center)
    assert abs(middle.x - SIZE / 2) < 1 and abs(middle.y - SIZE / 2) < 1
    assert view.fit([crate, far]).camera.target != tuple(far.world_bbox.center)


def test_fit_refuses_a_world_with_nothing_to_frame() -> None:
    view = scene3d.View3D(scene3d.World(), _camera())
    with pytest.raises(ValueError, match="no visible mesh"):
        view.fit()


def test_a_copy_keeps_the_world_as_it_was() -> None:
    world, crate, _, view = _scene()
    copy = view.clone()
    drawn = copy.to_string()
    crate.translate(1, 0, 0)
    assert copy.world is not world and copy.camera is not view.camera
    assert copy.to_string() == drawn and view.to_string() != drawn


def test_a_copy_of_a_view_with_edge_lines_has_its_own_lines() -> None:
    view = scene3d.View3D(scene3d.box(), _camera(), edges="silhouette")
    copy = view.clone()
    assert copy.edges is not None and copy.edges is not view.edges and copy.edges.parent is copy


def test_a_changed_world_still_follows_the_document_theme() -> None:
    dark = svg.themes.default.dark.palette["accent"].hex.lower()
    world = scene3d.World()
    crate = world.add(scene3d.box(material=scene3d.Flat("accent")))
    doc = svg.Document(SIZE, SIZE, color_scheme="dark")
    doc.add(scene3d.View3D(world, _camera(), width=SIZE, height=SIZE))
    assert dark in doc.to_string().lower()
    crate.rotate_y(25)
    assert dark in doc.to_string().lower()


def test_a_reopened_view_shows_changes_to_its_world() -> None:
    _, _, doc, _ = _scene()
    opened = svg.Document.from_string(doc.to_string())
    view = opened.root[-1]
    assert isinstance(view, scene3d.View3D)
    before = opened.to_string()
    view.camera.orbit(azimuth=120)
    assert opened.to_string() != before


def test_a_world_that_grows_past_the_limit_switches_to_raster_once() -> None:
    world = scene3d.World()
    world.add(scene3d.box())
    view = scene3d.View3D(world, _camera(), max_vector_faces=100)
    assert view.renderer == "vector"
    world.add(scene3d.sphere(segments=32, rings=16))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        assert view.renderer == "raster"
        world.children[0].translate(0.1, 0, 0)
        assert view.renderer == "raster"
    assert len([w for w in caught if w.category is svg.errors.ExportLossWarning]) == 1


def test_view_sizes_take_lengths() -> None:
    view = scene3d.View3D(scene3d.box(), _camera(), width="2in", height="1in", seam="0.5px", background="white")
    assert view.bbox == svg.BBox(0, 0, 192, 96)
    with pytest.raises(ValueError, match="absolute unit"):
        scene3d.View3D(scene3d.box(), _camera(), width="50%")


def test_a_copy_in_a_dark_document_paints_its_own_world() -> None:
    dark = svg.themes.default.dark.palette["accent"].hex.lower()
    world = scene3d.World()
    crate = world.add(scene3d.box(material=scene3d.Flat("accent")))
    view = scene3d.View3D(world, _camera(), width=SIZE, height=SIZE)
    doc = svg.Document(SIZE, SIZE, color_scheme="dark")
    copy = doc.add(view.clone())
    drawn = [str(face.d) for face in copy.faces]
    crate.translate(1, 0, 0)
    written = doc.to_string().lower()
    assert dark in written and [str(face.d) for face in copy.faces] == drawn
    assert all(path.lower() in written for path in drawn)


def test_a_model_read_from_a_file_copies_with_its_source() -> None:
    part = scene3d.load(scene3d.box().export("obj"))
    twin = part.clone()
    assert twin.source is not None and twin.source.format == "obj"
    model = svg.Model3D(part, width=SIZE, height=SIZE)
    assert model.clone().world.source is not None
