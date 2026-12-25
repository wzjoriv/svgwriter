"""3D renderers: the registry, View3D(renderer=), the automatic choice and its warning, saving the choice."""

import warnings
from typing import Any

import pytest

import svgwriter as svg
from svgwriter import scene3d


def _camera() -> scene3d.PerspectiveCamera:
    return scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=4)


def _params(view: scene3d.View3D) -> dict[str, Any]:
    params = view.to_params()
    assert params is not None
    return params


def _outline(job: scene3d.renderers.RenderJob) -> scene3d.renderers.RenderResult:
    return scene3d.renderers.RenderResult([svg.rect(0, 0, job.width, job.height, fill="none", stroke="black")],
                                          {"stroke-width": 2.0})


def test_built_in_renderers_are_registered() -> None:
    assert {"vector", "raster"} <= set(svg.registry.renderer3d.list())
    assert scene3d.renderers.list() == sorted(svg.registry.renderer3d.list())
    assert svg.registry.renderer3d.group == "svgwriter.renderer3d"
    assert "renderer3d" in svg.registry.list("platform")


def test_vector_is_the_default_and_reported() -> None:
    view = scene3d.View3D(scene3d.box(), _camera())
    assert view.renderer == "vector"
    named = scene3d.View3D(scene3d.box(), _camera(), renderer="vector")
    assert [child.to_string() for child in view] == [child.to_string() for child in named]
    assert "renderer" not in _params(view) and _params(named)["renderer"] == "vector"


def test_a_registered_renderer_draws_the_view() -> None:
    svg.registry.renderer3d(_outline, name="zz-outline")
    try:
        view = scene3d.View3D(scene3d.box(), _camera(), width=80, height=60, renderer="zz-outline")
        assert view.renderer == "zz-outline"
        assert [child.tag for child in view] == ["rect"]
        assert view.get("stroke-width") == 2.0
        assert view.faces == [] and view.shadow is None
        given = scene3d.View3D(scene3d.box(), _camera(), renderer="zz-outline", stroke_width=5)
        assert given.get("stroke-width") == 5
    finally:
        svg.registry.renderer3d.unregister("zz-outline")


def test_the_job_carries_the_view_options() -> None:
    seen: list[scene3d.renderers.RenderJob] = []

    def record(job: scene3d.renderers.RenderJob) -> scene3d.renderers.RenderResult:
        seen.append(job)
        return scene3d.renderers.RenderResult([])

    svg.registry.renderer3d(record, name="zz-record")
    try:
        world = scene3d.World(ground=0)
        view = scene3d.View3D(world, _camera(), width=50, height=40, visibility="sort", hidden="keep", seam=0,
                              light=(0, 1, 0), dpi=96, renderer="zz-record")
        assert not seen
        assert len(view) == 1
        job = seen[0]
        assert (job.world, job.camera, job.width, job.height) == (world, view.camera, 50.0, 40.0)
        assert (job.visibility, job.hidden, job.seam, job.light, job.dpi) == ("sort", "keep", 0.0, (0, 1, 0), 96.0)
        assert job.ground == world.ground and job.pixels == (50, 40)
        assert [child.tag for child in view] == ["rect"]
    finally:
        svg.registry.renderer3d.unregister("zz-record")


def test_unknown_and_wrong_renderers_raise() -> None:
    with pytest.raises(svg.errors.UnknownNameError, match="did you mean 'raster'|'raster'"):
        scene3d.View3D(scene3d.box(), _camera(), renderer="rastr")
    with pytest.raises(TypeError, match="renderer"):
        scene3d.View3D(scene3d.box(), _camera(), renderer=3)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="dpi"):
        scene3d.View3D(scene3d.box(), _camera(), dpi=0)


def test_many_faces_switch_to_raster_with_one_warning() -> None:
    ball = scene3d.sphere(segments=32, rings=16)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        view = scene3d.View3D(ball, _camera(), width=60, height=40, max_vector_faces=100)
    assert view.renderer == "raster"
    assert [child.tag for child in view] == ["image"]
    losses = [w for w in caught if w.category is svg.errors.ExportLossWarning]
    assert len(losses) == 1
    assert str(losses[0].message) == 'View3D: 512 faces, drawn as raster; pass renderer="vector" to keep paths'
    assert losses[0].filename == __file__


def test_naming_a_renderer_never_warns() -> None:
    ball = scene3d.sphere(segments=32, rings=16)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert scene3d.View3D(ball, _camera(), max_vector_faces=100, renderer="vector").renderer == "vector"
        assert scene3d.View3D(ball, _camera(), max_vector_faces=512).renderer == "vector"


def test_the_choice_is_saved_only_when_given() -> None:
    plain = scene3d.View3D(scene3d.box(), _camera(), width=80, height=60)
    assert "renderer" not in _params(plain) and "dpi" not in _params(plain)
    chosen = scene3d.View3D(scene3d.box(), _camera(), width=80, height=60, renderer="raster", dpi=96,
                            max_vector_faces=10)
    params = _params(chosen)
    assert (params["renderer"], params["dpi"], params["max_vector_faces"]) == ("raster", 96.0, 10)
    again = scene3d.View3D.from_params(params)
    assert again.renderer == "raster" and again.to_string() == chosen.to_string()
    doc = svg.Document(80, 60)
    doc.add(chosen)
    opened = svg.Document.from_string(doc.to_string())[0]
    assert isinstance(opened, scene3d.View3D) and opened.renderer == "raster"


def test_a_themed_custom_renderer_draws_again_under_the_document_theme() -> None:
    def tinted(job: scene3d.renderers.RenderJob) -> scene3d.renderers.RenderResult:
        color = scene3d.Flat("accent").rgb
        return scene3d.renderers.RenderResult([svg.rect(0, 0, 4, 4, fill=svg.Color(color))])

    svg.registry.renderer3d(tinted, name="zz-tinted")
    try:
        dark = svg.themes.default.dark
        doc = svg.Document(40, 40, theme=dark)
        doc.add(scene3d.View3D(scene3d.box(), _camera(), width=40, height=40, background="white", renderer="zz-tinted"))
        written = doc.to_string().lower()
        assert svg.Color(dark.palette["accent"]).hex.lower() in written
        assert written.count("<rect") == 2
    finally:
        svg.registry.renderer3d.unregister("zz-tinted")


def test_the_catalog_sheet_draws_each_renderer() -> None:
    from svgwriter.library.scene3d._previews import renderer_preview

    assert [child.tag for child in renderer_preview("raster")] == ["image"]
    assert renderer_preview("vector").faces
