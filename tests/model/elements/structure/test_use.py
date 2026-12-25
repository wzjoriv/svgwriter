"""Linked clones: a ``<use>`` of a symbol takes its size, and ``unlinked`` turns one back into a copy drawn the same."""

from __future__ import annotations

from typing import Any

import pytest

import vecscript as vs


def _mark(**kwargs: Any) -> vs.Symbol:
    return vs.Symbol(vs.circle(12, 12, 10), view_box=(0, 0, 24, 24), **kwargs)


def test_a_linked_clone_of_a_symbol_takes_its_view_box_size() -> None:
    link = _mark().clone(linked=True)
    assert (link.width, link.height) == (24, 24)
    assert vs.circle(0, 0, 1).clone(linked=True).width is None


def test_unlinked_draws_what_the_use_shows() -> None:
    doc = vs.Document(120, 60)
    link = doc.add(_mark().clone(linked=True))
    link.width = link.height = 48
    link.set("x", 10)
    other = doc.add(vs.Use(vs.rect(0, 0, 10, 10, fill="red"), x=70, y=5, opacity=0.5)).rotate(10)
    before = vs.ops.rasterize(doc)
    for use in (link, other):
        copy = use.unlinked()
        at = doc.root.children.index(use)
        doc.root.remove(use)
        doc.root.insert(at, copy)
    assert "<use" not in doc.to_string()
    assert vs.ops.rasterize(doc) == pytest.approx(before, abs=2e-2)


def test_unlinked_clips_only_what_reaches_outside() -> None:
    inside = _mark().clone(linked=True).unlinked()
    outside = vs.Symbol(vs.circle(12, 12, 14), view_box=(0, 0, 24, 24)).clone(linked=True).unlinked()
    visible = vs.Symbol(vs.circle(12, 12, 14), view_box=(0, 0, 24, 24), overflow="visible").clone(linked=True)
    assert "clip-path" not in str(inside) and "clip-path" in str(outside)
    assert "clip-path" not in str(visible.unlinked())


def test_unlinked_needs_a_target() -> None:
    with pytest.raises(ValueError, match="missing"):
        vs.Use("#missing").unlinked()
