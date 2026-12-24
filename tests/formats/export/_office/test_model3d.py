"""3D models in PowerPoint and Word: written as a GLB part with the drawing as picture, read back as a Model3D."""

from __future__ import annotations

import io
import math
import re
import zipfile

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d

pytest.importorskip("pptx")
pytest.importorskip("docx")

MODEL_RELATIONSHIP = "http://schemas.microsoft.com/office/2017/06/relationships/model3d"
POWERPOINT_MODEL = (
    '<p:graphicFrame xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
    'xmlns:am3d="http://schemas.microsoft.com/office/drawing/2017/model3d"><p:xfrm><a:off x="1607957" y="1015999"/>'
    '<a:ext cx="2372085" cy="2286001"/></p:xfrm><a:graphic><a:graphicData '
    'uri="http://schemas.microsoft.com/office/drawing/2017/model3d"><am3d:model3d r:embed="rId2"><am3d:camera>'
    '<am3d:pos x="0" y="0" z="81469202"/><am3d:up dx="0" dy="36000000" dz="0"/><am3d:lookAt x="0" y="0" z="0"/>'
    '<am3d:perspective fov="2700000"/></am3d:camera><am3d:trans><am3d:meterPerModelUnit n="1000000" d="1000000"/>'
    '<am3d:preTrans dx="0" dy="0" dz="0"/><am3d:rot ay="1800000"/><am3d:postTrans dx="0" dy="0" dz="0"/>'
    '</am3d:trans><am3d:objViewport viewportSz="2992220"/></am3d:model3d></a:graphicData></a:graphic>'
    "</p:graphicFrame>")
"""A unit cube PowerPoint inserted and turned 30 degrees about y, as PowerPoint saved it."""


def _shop(background: str | None = "#eef") -> scene3d.World:
    shop = scene3d.World(background=background)
    shop.add(scene3d.box(material=scene3d.Lambert("tomato"), name="crate")).translate(-0.8, 0.5, 0)
    shop.add(scene3d.sphere(0.6, material=scene3d.Lambert("teal"), name="ball")).translate(0.8, 0.6, 0)
    return shop


def _drawing(source: scene3d.Node | bytes, camera: scene3d.Camera | None = None) -> tuple[svg.Document, svg.Model3D]:
    doc = svg.Document(480, 270)
    model = doc.add(svg.Model3D(source, camera=camera, width=320, height=220)).translate(20, 30)
    doc.text("A shop", font_size=18).below(model, gap=6, align="left")
    return doc, model


def _export(doc: svg.Document, name: str, **options: object) -> bytes:
    data = doc.export(name, **options)
    assert isinstance(data, bytes)
    return data


def _fov(model: svg.Model3D) -> float:
    camera = model.camera
    assert isinstance(camera, scene3d.PerspectiveCamera)
    return camera.fov


def _parts(data: bytes) -> dict[str, bytes]:
    archive = zipfile.ZipFile(io.BytesIO(data))
    return {name: archive.read(name) for name in archive.namelist()}


def test_a_model3d_is_a_3d_model_in_powerpoint_with_its_drawing_as_picture() -> None:
    glb = _shop().export("glb")
    parts = _parts(_export(_drawing(glb)[0], "pptx"))
    slide = parts["ppt/slides/slide1.xml"].decode()
    assert parts["ppt/media/model3d1.glb"] == glb
    assert MODEL_RELATIONSHIP in parts["ppt/slides/_rels/slide1.xml.rels"].decode()
    assert "model/gltf.binary" in parts["[Content_Types].xml"].decode()
    assert re.search(r'<mc:Choice [^>]*Requires="am3d"><p:graphicFrame', slide)
    shown = re.search(r'<p:graphicFrame.*?<p:cNvPr id="(\d+)"', slide)
    fallback = re.search(r"<mc:Fallback><p:pic.*?<p:cNvPr id=\"(\d+)\".*?<a:blip r:embed=\"(\w+)\"", slide)
    assert shown and fallback and shown.group(1) == fallback.group(1)
    assert f'<am3d:blip r:embed="{fallback.group(2)}"/>' in slide


def test_a_painted_background_stays_a_shape_behind_the_model() -> None:
    slide = _parts(_export(_drawing(_shop())[0], "pptx"))["ppt/slides/slide1.xml"].decode()
    assert slide.index("<p:sp>") < slide.index("<mc:AlternateContent")
    bare = scene3d.World()
    bare.add(scene3d.box())
    slide = _parts(_export(_drawing(bare)[0], "pptx"))["ppt/slides/slide1.xml"].decode()
    assert slide.index("<mc:AlternateContent") < slide.index("<p:sp>")


def test_views_stay_shapes_unless_view3d_asks_for_models() -> None:
    doc = svg.Document(300, 200)
    doc.add(scene3d.View3D(_shop(), scene3d.PerspectiveCamera().orbit(azimuth=30, distance=6), width=300, height=200))
    assert not any(name.endswith(".glb") for name in _parts(_export(doc, "pptx")))
    assert "word/media/model3d1.glb" in _parts(_export(doc, "docx", view3d="model"))
    assert "ppt/media/model3d1.glb" in _parts(_export(doc, "pptx", view3d="model"))
    with pytest.raises(ValueError, match="view3d"):
        doc.export("pptx", view3d="movie")


@pytest.mark.parametrize("name", ["pptx", "docx"])
def test_models_read_back_as_model3d_seen_the_same_way(name: str) -> None:
    camera = scene3d.PerspectiveCamera(fov=40).orbit(azimuth=25, elevation=15, distance=4, target=(0.3, 0.2, 0))
    doc, model = _drawing(_shop(background=None), camera=camera)
    opened = _open(_export(doc, name), name)
    models = [element for element in opened.root.iter() if isinstance(element, svg.Model3D)]
    assert len(models) == 1
    found = models[0]
    assert _fov(found) == pytest.approx(40, abs=1e-3)
    assert np.allclose(found.camera.position, camera.position, atol=1e-4)
    assert np.allclose(found.camera.target, camera.target, atol=1e-4)
    assert found.bbox is not None and model.bbox is not None
    assert np.allclose(tuple(found.bbox), tuple(model.bbox), atol=0.5)


def _open(data: bytes, name: str) -> svg.Document:
    reader = svg.formats.reader(name)
    assert reader is not None
    opened = reader.read(data)
    assert isinstance(opened, svg.Document)
    return opened


def test_the_view_powerpoint_saved_reads_back_through_its_turn_and_viewport() -> None:
    from lxml import etree  # type: ignore[attr-defined]

    from svgwriter.formats.export._office._model3d_read import model_frame, read_model

    frame = etree.fromstring(POWERPOINT_MODEL)
    cube = scene3d.box().export("glb")
    found = read_model(frame, {"rId2": cube}.get, *model_frame(frame))
    assert isinstance(found, svg.Model3D)
    reach = 81469202 / 36_000_000
    turn = math.radians(30)
    assert np.allclose(found.camera.position, [-reach * math.sin(turn), 0, reach * math.cos(turn)], atol=1e-6)
    fov = math.degrees(2 * math.atan(math.tan(math.radians(22.5)) * 2286001 / 2992220))
    assert _fov(found) == pytest.approx(fov)
    assert read_model(frame, {}.get, *model_frame(frame)) is None


def test_a_model_whose_file_cannot_be_read_comes_back_as_its_picture() -> None:
    parts = _parts(_export(_drawing(_shop())[0], "pptx"))
    parts["ppt/media/model3d1.glb"] = b"glTF broken"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in parts.items():
            archive.writestr(name, data)
    opened = _open(buffer.getvalue(), "pptx")
    assert not any(isinstance(element, svg.Model3D) for element in opened.root.iter())
    assert any(element.tag == "image" for element in opened.root.iter())


def _models(doc: svg.Document) -> list[svg.Model3D]:
    return [element for element in doc.root.iter() if isinstance(element, svg.Model3D)]


@pytest.mark.parametrize("name", ["pptx", "docx"])
def test_a_named_model_in_a_group_keeps_its_name_title_and_group(name: str) -> None:
    doc = svg.Document(480, 300)
    stand = doc.add(svg.Group(id="stand"))
    stand.rect(0, 0, 340, 260, fill="#ddd")
    crate = stand.add(svg.Model3D(_shop(), width=320, height=220, id="crate")).translate(10, 20)
    crate.add(svg.Title("A crate"))
    doc.circle(20, 0, 20, fill="gold").right_of(stand, gap=40)
    data = _export(doc, name)
    named = 'name="crate" descr="A crate" title="A crate"'
    markup = _parts(data)["ppt/slides/slide1.xml" if name == "pptx" else "word/document.xml"].decode()
    assert markup.count(named) == 2  # the model and its picture
    if name == "pptx":
        assert re.search(r'<p:grpSp>.*name="stand".*<mc:AlternateContent.*</p:grpSp>', markup)
    [model] = _models(_open(data, name))
    assert model.label == "crate" and [child.text_content for child in model.children if isinstance(child, svg.Title)] == ["A crate"]
    if name == "pptx":
        assert model.parent is not None and model.parent.label == "stand"
