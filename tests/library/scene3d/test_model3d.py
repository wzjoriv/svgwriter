"""svg.Model3D: a model file, its bytes or a node drawn on the page, saved as a model file or as SVG, turned in HTML."""

from __future__ import annotations

import base64
import io
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d


def _shop() -> scene3d.World:
    shop = scene3d.World(background="#eef")
    shop.add(scene3d.box(material=scene3d.Lambert("tomato"), name="crate")).translate(-0.8, 0.5, 0)
    shop.add(scene3d.sphere(0.6, material=scene3d.Flat("teal"), name="ball")).translate(0.8, 0.6, 0)
    return shop


def test_a_model_from_a_file_its_bytes_or_a_node(tmp_path: Path) -> None:
    path = _shop().save(tmp_path / "shop.glb")
    from_file, from_bytes = svg.Model3D(path), svg.Model3D(path.read_bytes(), format="glb")
    from_node = svg.Model3D(_shop())
    assert from_file.world.source is not None and from_file.world.source.name == "shop.glb"
    assert from_file.to_string() == from_bytes.to_string()
    assert len(from_node.faces) > 0 and from_node.world.source is None
    with pytest.raises(FileNotFoundError):
        svg.Model3D(tmp_path / "missing.glb")


def test_without_a_camera_it_frames_the_model_from_above_and_to_the_right() -> None:
    model = svg.Model3D(scene3d.box(4, 1, 1), width=200, height=100)
    box = model.bbox
    assert box is not None and box.x >= 0 and box.y >= 0 and box.x + box.width <= 200 and box.y + box.height <= 100
    assert max(box.width / 200, box.height / 100) > 0.85
    eye = np.asarray(model.camera.position)
    assert eye[0] > 0 and eye[1] > 0 and eye[2] > 0


def test_a_given_camera_stays_where_it_is_unless_fit_is_asked() -> None:
    camera = scene3d.PerspectiveCamera().orbit(azimuth=-40, elevation=10, distance=30)
    assert svg.Model3D(scene3d.box(), camera=camera).camera.position == camera.position
    framed = scene3d.PerspectiveCamera().orbit(azimuth=-40, elevation=10, distance=30)
    svg.Model3D(scene3d.box(), camera=framed, fit=True)
    assert np.linalg.norm(framed.position) < 30


def test_save_writes_a_model_file_by_its_extension_and_svg_otherwise(tmp_path: Path) -> None:
    model = svg.Model3D(_shop(), width=120, height=90)
    model.save(tmp_path / "shop.stl")
    model.save(tmp_path / "shop.svg")
    assert scene3d.load(tmp_path / "shop.stl").source is not None
    assert (tmp_path / "shop.svg").read_text(encoding="utf-8").lstrip().startswith(("<?xml", "<g", "<svg"))
    with pytest.raises(ValueError, match="only reads"):
        model.save(tmp_path / "shop.off")


def test_a_saved_svg_opens_as_a_model3d_that_draws_the_same() -> None:
    doc = svg.Document(240, 180)
    model = doc.add(svg.Model3D(scene3d.torus(material=scene3d.Lambert("teal")), width=240, height=180))
    opened = svg.Document.from_string(doc.to_string())[0]
    assert type(opened) is svg.Model3D
    assert opened.to_string() == model.to_string()


def test_a_model_drawn_by_the_raster_renderer_is_one_picture_that_reopens_the_same() -> None:
    model = svg.Model3D(_shop(), width=120, height=90, renderer="raster", dpi=96)
    assert model.renderer == "raster" and [child.tag for child in model if child.tag == "image"] == ["image"]
    again = svg.Model3D.from_params(model.to_params() or {})
    assert again.renderer == "raster" and again.to_string() == model.to_string()
    doc = svg.Document(120, 90)
    doc.add(model)
    data = doc.export("pptx", view3d="model")
    assert isinstance(data, bytes)
    with zipfile.ZipFile(io.BytesIO(data)) as deck:
        assert [name for name in deck.namelist() if name.endswith(".glb")] == ["ppt/media/model3d1.glb"]


def test_model3d_is_a_listed_component() -> None:
    assert "scene3d.model" in svg.components.list("3d")
    assert svg.components.get("scene3d.model") is svg.Model3D


def _page(doc: svg.Document, **options: object) -> str:
    page = doc.export("html", **options)
    assert isinstance(page, str)
    return page


def _page_models(page: str) -> list[dict]:
    found = re.search(r"const models = (\[.*?\]);\n", page)
    assert found is not None
    return json.loads(found.group(1))


def test_an_html_page_turns_each_model_and_leaves_the_drawing_unmarked() -> None:
    doc = svg.Document(500, 200)
    model = doc.add(svg.Model3D(_shop(), width=240, height=180))
    view = doc.add(scene3d.View3D(scene3d.box(), scene3d.PerspectiveCamera(), width=240, height=180)).right_of(model)
    page = _page(doc)
    models = _page_models(page)
    assert len(models) == 1 and page.count('data-svgwriter-model3d="0"') == 1
    assert "data-svgwriter-model3d" not in doc.to_string()
    data = models[0]
    assert data["size"] == [240.0, 180.0] and data["backed"] is True
    assert np.allclose(data["eye"], model.camera.position)
    assert base64.b64decode(data["glb"])[:4] == b"glTF"
    assert len(_page_models(_page(doc, view3d="model"))) == 2
    assert view.faces


def test_the_page_viewer_reads_models_written_afresh_while_office_gets_the_file_bytes() -> None:
    data = _shop().export("glb")
    loaded = scene3d.load(data)
    model = svg.Model3D(loaded)
    exported = model.__svgwriter_model3d__("picture")
    assert exported is not None and exported["glb"] == data
    assert base64.b64decode(exported["viewer"]["glb"]) == scene3d.formats.Glb().write(loaded)


def test_unknown_view3d_values_raise() -> None:
    doc = svg.Document(10, 10)
    with pytest.raises(ValueError, match="view3d is 'picture' or 'model'"):
        doc.export("html", view3d="movie")
