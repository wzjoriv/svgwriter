"""The built-in material finishes: listed, usable by name, themed, and saved as plain Lambert or Flat."""

import pytest

import svgwriter as svg
from svgwriter import scene3d

pytestmark = pytest.mark.pure

FINISHES = ("clay", "plastic", "paper", "chalk", "rubber", "slate", "glass", "ghost", "silhouette")


def test_finishes_are_listed_and_reachable() -> None:
    assert set(FINISHES) <= set(svg.registry.material.list())
    for name in FINISHES:
        assert getattr(scene3d.materials, name) is svg.registry.material.get(name)


@pytest.mark.parametrize("name", FINISHES)
def test_a_finish_by_name_renders_saves_and_reopens(name: str) -> None:
    mesh = scene3d.box(material=name)
    assert isinstance(mesh.material, scene3d.Flat if name == "silhouette" else scene3d.Lambert)
    camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=5)
    doc = svg.Document(120, 90)
    view = doc.add(scene3d.View3D(mesh, camera, width=120, height=90))
    assert view.faces
    back = svg.Document.from_string(doc.to_string())[0]
    assert isinstance(back, scene3d.View3D) and isinstance(back.world, scene3d.Mesh)
    assert vars(back.world.material) == vars(mesh.material)


def test_finish_options_replace_its_own() -> None:
    tinted = scene3d.materials.glass("tomato", opacity=0.8, render_order=2)
    assert (tinted.color, tinted.opacity, tinted.double_sided, tinted.render_order) == ("tomato", 0.8, True, 2)
    with pytest.raises(ValueError, match="ambient"):
        scene3d.materials.clay(ambient=2)


def test_themed_finishes_follow_the_theme() -> None:
    for name in ("plastic", "ghost", "silhouette"):
        material = svg.registry.material.get(name)()
        with svg.themes.get("default").dark:
            dark = material.rgb
        assert dark != material.rgb


def test_shadows_get_deeper_from_paper_to_plastic() -> None:
    ambient = [svg.registry.material.get(name)().ambient for name in ("paper", "chalk", "clay", "plastic")]
    assert ambient == sorted(ambient, reverse=True)
