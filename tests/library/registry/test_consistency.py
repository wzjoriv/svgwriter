"""Every registry kind is wired the same way: entry-point group, catalogue, preview and docs row.

A new kind fails here until it is placed in each table below (or, with a reason, in an exemption).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

import svgwriter as svg
from svgwriter._internal._previews import _registry_sample
from svgwriter._internal._registry import Registry

DOCS = Path(__file__).resolve().parents[3] / "docs"
NOT_KINDS = frozenset({"Event", "Space"})
"""Types exported beside the registries, not registries themselves."""

KINDS = sorted(name for name in svg.registry.__all__ if name not in NOT_KINDS)

CATALOGUES: dict[str, Callable[[], Any]] = {
    "clipboard_format": lambda: svg.clipboard.known,
    "color_space": lambda: svg.colors.spaces,
    "component": lambda: svg.components,
    "effect": lambda: svg.effects,
    "filter": lambda: svg.filters,
    "format": lambda: svg.formats,
    "gradient": lambda: svg.gradients,
    "interaction": lambda: svg.interactions,
    "marker": lambda: svg.markers,
    "path_effect": lambda: svg.path_effects,
    "pattern": lambda: svg.patterns,
    "profile": lambda: svg.colors.profiles,
    "project_preset": lambda: svg.project.presets,
    "renderer": lambda: svg.renderers,
    "shape": lambda: svg.paths,
    "size": lambda: svg.sizes,
    "theme": lambda: svg.themes,
}
"""Where each kind is browsed: an object whose ``list()`` names the registry's entries."""

NO_CATALOGUE = frozenset({"animation", "callout", "converter", "event", "font", "interpolator", "material",
                          "shape_3d"})
"""Kinds browsed only through ``svg.registry.<kind>`` so far."""

NO_PICTURE = frozenset({"clipboard_format", "color_space", "converter", "event", "format", "interaction",
                        "interpolator", "profile", "project_preset", "renderer"})
"""Kinds whose entries are not drawable: their catalogue sheet shows names only."""


def test_the_tables_cover_every_kind() -> None:
    assert set(CATALOGUES).isdisjoint(NO_CATALOGUE)
    assert {*CATALOGUES, *NO_CATALOGUE} == set(KINDS)
    assert NO_PICTURE <= set(KINDS)


@pytest.mark.parametrize("kind", KINDS)
def test_registry_entry_point_group_and_hint(kind: str) -> None:
    registry = getattr(svg.registry, kind)
    assert isinstance(registry, Registry)
    assert registry.group == f"svgwriter.{kind}"
    assert registry.adds == f"svg.registry.{kind}"


@pytest.mark.parametrize("kind", sorted(CATALOGUES))
def test_catalogue_lists_the_registry(kind: str) -> None:
    registry = getattr(svg.registry, kind)
    assert set(CATALOGUES[kind]().list()) == set(registry.list())


@pytest.mark.parametrize("kind", KINDS)
def test_preview(kind: str) -> None:
    registry = getattr(svg.registry, kind)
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
        assert drawn, f"no {kind} entry has a picture on its catalogue sheet"


@pytest.mark.parametrize("kind", KINDS)
def test_docs_row(kind: str) -> None:
    page = (DOCS / "development" / "registries.md").read_text(encoding="utf-8")
    assert f"| `svg.registry.{kind}` |" in page
