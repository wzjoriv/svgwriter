"""Every registry kind is wired the same way: entry-point group, catalog, preview and docs row.

A new kind fails here until it is placed in each table below (or, with a reason, in an exemption).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

import vecscript as vs
from vecscript._internal._previews import _registry_sample
from vecscript._internal._registry import Registry

DOCS = Path(__file__).resolve().parents[3] / "docs"
KINDS = vs.registry.list()

CATALOGS: dict[str, Callable[[], Any]] = {
    "animation": lambda: vs.animations,
    "callout": lambda: vs.callouts,
    "converter": lambda: vs.converters,
    "event": lambda: vs.events,
    "font": lambda: vs.fonts,
    "interpolator": lambda: vs.interpolators,
    "map_provider": lambda: vs.geo.providers,
    "material": lambda: vs.scene3d.materials,
    "mesh_format": lambda: vs.scene3d.formats,
    "shape3d": lambda: vs.shapes3d,
    "clipboard_format": lambda: vs.clipboard.known,
    "color_space": lambda: vs.colors.spaces,
    "component": lambda: vs.components,
    "effect": lambda: vs.effects,
    "filter": lambda: vs.filters,
    "format": lambda: vs.formats,
    "gradient": lambda: vs.gradients,
    "icon": lambda: vs.icons,
    "interaction": lambda: vs.interactions,
    "marker": lambda: vs.markers,
    "path_effect": lambda: vs.path_effects,
    "pattern": lambda: vs.patterns,
    "profile": lambda: vs.colors.profiles,
    "project_preset": lambda: vs.Project.presets,
    "colormap": lambda: vs.colors.colormaps,
    "renderer": lambda: vs.renderers,
    "renderer3d": lambda: vs.scene3d.renderers,
    "shape": lambda: vs.paths,
    "size": lambda: vs.sizes,
    "theme": lambda: vs.themes,
    "video_backend": lambda: vs.video.backends,
}
"""Where each kind is browsed: an object whose ``list()`` names the registry's entries."""


NO_PICTURE = frozenset({"clipboard_format", "color_space", "converter", "event", "format", "interaction",
                        "interpolator", "map_provider", "mesh_format", "project_preset", "renderer", "video_backend"})
"""Kinds whose entries are not drawable: their catalog sheet shows names only."""


def test_the_tables_cover_every_kind() -> None:
    assert set(CATALOGS) == set(KINDS)
    assert NO_PICTURE <= set(KINDS)


@pytest.mark.parametrize("kind", KINDS)
def test_registry_entry_point_group_and_hint(kind: str) -> None:
    registry = getattr(vs.registry, kind)
    assert isinstance(registry, Registry)
    assert registry.group == f"vecscript.{kind}"
    assert registry.adds == f"vs.registry.{kind}"


@pytest.mark.parametrize("kind", sorted(CATALOGS))
def test_catalog_lists_the_registry(kind: str) -> None:
    registry = getattr(vs.registry, kind)
    assert set(CATALOGS[kind]().list()) == set(registry.list())


@pytest.mark.parametrize("kind", KINDS)
def test_preview(kind: str) -> None:
    registry = getattr(vs.registry, kind)
    samples = []
    for name in registry.list():
        try:
            samples.append(_registry_sample(registry, name))
        except Exception:  # noqa: BLE001, S112 - entries needing arguments are skipped, as on the sheet
            continue
    drawn = [sample for sample in samples if sample is not None]
    if kind in NO_PICTURE:
        assert not drawn, f"{kind} entries now have a picture; drop the kind from NO_PICTURE"
    elif registry.list():
        assert drawn, f"no {kind} entry has a picture on its catalog sheet"


@pytest.mark.parametrize("kind", KINDS)
def test_docs_row(kind: str) -> None:
    page = (DOCS / "development" / "registries.md").read_text(encoding="utf-8")
    assert f"| `vs.registry.{kind}` |" in page
