"""Saved files name what they hold by registered names, never by Python module paths, so moving a module
inside vecscript never breaks reopening a file."""

from __future__ import annotations

import re

import pytest

import vecscript as vs
from vecscript import scene3d
from vecscript._internal._component import COMPONENTS
from vecscript.library.scene3d._saved import _kinds

MODULE_PATH = re.compile(r"\bvecscript\.[a-z_]\w*")


def _saved() -> str:
    doc = vs.Document(300, 200)
    doc.add(vs.VStack(vs.rect(0, 0, 20, 10), vs.text("hi"), padding=4))
    doc.add(vs.components.star(50, 50, 5, 20, 10))
    world = scene3d.World()
    world.add(scene3d.box(), scene3d.sphere())
    camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=5)
    doc.add(scene3d.View3D(world, camera, width=120, height=90))
    return doc.to_string()


def _kinds_of(root: vs.Element) -> list[str]:
    return [type(element).__name__ for element in root.iter() if isinstance(element, (vs.VStack, scene3d.View3D))]


def test_a_saved_file_holds_no_module_paths() -> None:
    assert MODULE_PATH.findall(_saved()) == []


def test_a_saved_file_reopens_after_its_modules_move(monkeypatch: pytest.MonkeyPatch) -> None:
    text = _saved()
    COMPONENTS.list()
    moved = [item for item in COMPONENTS.builtins.values() if isinstance(item, type)] + list(_kinds().values())
    for cls in moved:
        monkeypatch.setattr(cls, "__module__", "vecscript.moved.elsewhere")
    opened = vs.Document.from_string(text)
    assert _kinds_of(opened.root) == ["VStack", "View3D"]
    view = next(element for element in opened.root.iter() if isinstance(element, scene3d.View3D))
    assert len(view.world.children) == 2
