from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter._internal._render._instances import expand_uses


def _expanded(doc: svg.Document) -> svg.Element:
    copy = doc.root.clone()
    expand_uses(copy)
    return copy


def test_many_uses_expand_in_order_without_ids() -> None:
    doc = svg.Document(100, 100)
    star = doc.define(svg.circle(0, 0, 2))
    for n in range(50):
        doc.use(star, (n, 0))
    groups = [e for e in _expanded(doc) if e.tag == "g"]
    assert [g.matrix.e for g in groups] == list(range(50))
    assert all(e.get("id") is None for g in groups for e in g.iter())


def test_expanding_uses_numbers_no_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    doc = svg.Document(100, 100)
    star = doc.define(svg.circle(0, 0, 2))
    for n in range(20):
        doc.use(star, (n, 0))
    calls = []
    real = svg.Element._auto_id_for
    monkeypatch.setattr(svg.Element, "_auto_id_for", lambda self, *a: calls.append(a) or real(self, *a))
    _expanded(doc)
    assert not calls


def test_explicit_use_id_moves_to_its_instance() -> None:
    doc = svg.Document(100, 100)
    star = doc.define(svg.circle(0, 0, 2))
    doc.use(star, (1, 0))
    doc.use(star, (2, 0), id="second")
    groups = [e for e in _expanded(doc) if e.tag == "g"]
    assert [g.get("id") for g in groups] == [None, "second"]
