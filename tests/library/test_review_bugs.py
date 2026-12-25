from __future__ import annotations

import subprocess
import sys

import pytest

import vecscript as vs
from vecscript._internal._registry import Catalog


def _fresh(code: str) -> str:
    result = subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True)
    return result.stdout.strip()


def test_smooth_works_in_a_fresh_process():
    out = _fresh("import vecscript as vs\n"
                 "el = vs.polygon([(0, 0), (40, 0), (20, 30)], stroke='black').smooth()\n"
                 "print('smooth' in vs.registry.path_effect.list())")
    assert out == "True"


def test_user_shape_is_an_attribute_of_paths():
    @vs.registry.shape
    def badgex(cx, cy, r):
        return vs.circle(cx, cy, r)

    try:
        assert "badgex" in vs.paths.list()
        assert vs.paths.badgex is badgex is vs.paths.get("badgex")
        assert "badgex" in dir(vs.paths)
    finally:
        vs.registry.shape.unregister("badgex")
    with pytest.raises(AttributeError):
        _ = vs.paths.badgex


def test_paths_module_attributes_still_resolve():
    assert callable(vs.paths.star) and "star" in dir(vs.paths) and "builtins" not in dir(vs.paths)


def test_animations_list_leaves_out_motion_methods():
    names = vs.animations.list()
    assert "on" not in names and "tween" not in names
    assert "fade_in" in names


@pytest.mark.parametrize("name", ["show", "list", "get", "find", "swatches"])
def test_catalog_method_names_are_reserved(name):
    assert hasattr(Catalog, name)
    with pytest.raises(ValueError, match="reserved"):
        vs.registry.shape.register(lambda: vs.Path("M0 0 h1"), name=name)
    assert name not in vs.registry.shape.user


@pytest.mark.parametrize("module", [vs.path_effects, vs.interactions])
def test_helpers_and_constants_stay_private(module):
    names = dir(module)
    assert "browsing" not in names
    assert not [n for n in names if n.isupper() or n == "add_hover_style"]
