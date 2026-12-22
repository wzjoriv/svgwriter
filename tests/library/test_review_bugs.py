from __future__ import annotations

import subprocess
import sys

import pytest

import svgwriter as svg
from svgwriter._internal._registry import Catalog


def _fresh(code: str) -> str:
    result = subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True)
    return result.stdout.strip()


def test_smooth_works_in_a_fresh_process():
    out = _fresh("import svgwriter as svg\n"
                 "el = svg.polygon([(0, 0), (40, 0), (20, 30)], stroke='black').smooth()\n"
                 "print('smooth' in svg.registry.path_effect.list())")
    assert out == "True"


def test_user_shape_is_an_attribute_of_paths():
    @svg.registry.shape
    def badgex(cx, cy, r):
        return svg.circle(cx, cy, r)

    try:
        assert "badgex" in svg.paths.list()
        assert svg.paths.badgex is badgex is svg.paths.get("badgex")
        assert "badgex" in dir(svg.paths)
    finally:
        svg.registry.shape.unregister("badgex")
    with pytest.raises(AttributeError):
        _ = svg.paths.badgex


def test_paths_module_attributes_still_resolve():
    assert callable(svg.paths.star) and "star" in dir(svg.paths) and "builtins" not in dir(svg.paths)


def test_animations_list_leaves_out_motion_methods():
    names = svg.animations.list()
    assert "on" not in names and "tween" not in names
    assert "fade_in" in names


@pytest.mark.parametrize("name", ["show", "list", "get", "find", "swatches"])
def test_catalog_method_names_are_reserved(name):
    assert hasattr(Catalog, name)
    with pytest.raises(ValueError, match="reserved"):
        svg.registry.shape.register(lambda: svg.Path("M0 0 h1"), name=name)
    assert name not in svg.registry.shape.user


@pytest.mark.parametrize("module", [svg.path_effects, svg.interactions])
def test_helpers_and_constants_stay_private(module):
    names = dir(module)
    assert "browsing" not in names
    assert not [n for n in names if n.isupper() or n == "add_hover_style"]
