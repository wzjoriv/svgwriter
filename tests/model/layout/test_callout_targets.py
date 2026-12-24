"""Callouts pointing at shapes of every kind, as a sticker sheet would: the tail stops on the outline, and a saved,
reopened, cloned or parsed callout (or connector) points at the same element and follows it."""

from __future__ import annotations

import math
import warnings
from collections.abc import Callable, Iterator
from typing import Any, cast

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._follow import is_follower
from svgwriter._internal._frames import space_matrix

DEFAULT = svg.themes.get("default")
TOUCHING = DEFAULT.replace(name="touching", dimensions={"callout.target_gap": 0})
"""A theme whose callout tips touch their targets, so a tip lies on the outline itself."""
SHAPES = ("speech", "rect", "round")
"""Bubble shapes whose tail ends in one sharp tip."""
PROBES = np.array([(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, 48, endpoint=False)])


def _diamond(doc: svg.Document) -> svg.Element:
    return doc.polygon([(300, 140), (350, 200), (300, 260), (250, 200)])


def _turned_box(doc: svg.Document) -> svg.Element:
    return doc.rect(260, 170, 80, 50).rotate(35)


def _nested(doc: svg.Document) -> svg.Element:
    outer = doc.add(svg.Group()).translate(300, 200).rotate(20)
    inner = outer.add(svg.Group()).scale(1.5, 0.8)
    inner.polygon([(-30, -20), (30, -20), (0, 30)])
    inner.circle(30, 0, 10)
    return outer


TARGETS: dict[str, Callable[[svg.Document], svg.Element]] = {
    "rect": lambda doc: doc.rect(260, 170, 80, 60),
    "rounded rect": lambda doc: doc.rect(250, 160, 100, 80, rx=30),
    "circle": lambda doc: doc.circle(300, 200, 40),
    "ellipse": lambda doc: doc.ellipse(300, 200, 60, 25),
    "polygon": _diamond,
    "path": lambda doc: doc.paths.star(300, 200, 45),
    "turned rect": _turned_box,
    "scaled ellipse": lambda doc: doc.ellipse(0, 0, 30, 30).scale(2, 0.6).translate(150, 330),
    "text": lambda doc: doc.text("Sticker", x=270, y=200, font_size=24).rotate(-25),
    "nested group": _nested,
}


def _present(value: Any) -> Any:
    """*value*, which the test expects to be there."""
    assert value is not None
    return value


def _inside(target: svg.Element, point: np.ndarray) -> bool:
    """Whether the page *point* lies inside what *target* draws: its shapes' fills, or a text's turned box."""
    if target.tag in ("g", "svg"):
        return any(_inside(child, point) for child in target if isinstance(child, svg.Element))
    if target.tag == "text":
        x, y = space_matrix(target).inverse().map(*point)
        box = target.local_bbox
        return box.x <= x <= box.right and box.y <= y <= box.bottom
    x, y = space_matrix(_present(target.parent)).inverse().map(*point)
    return bool(target.contains(x, y))


def _reach(target: svg.Element, point: np.ndarray, radius: float) -> tuple[bool, bool]:
    """Whether some and whether all of the points *radius* away from *point* lie inside *target*."""
    inside = [_inside(target, point + radius * probe) for probe in PROBES]
    return any(inside), all(inside)


def _tip(say: svg.Callout) -> np.ndarray:
    """The tail's tip on the page: the bubble's point farthest out of the callout's box."""
    width, height = say._size
    nodes = say.parts.bubble.d.nodes
    out = np.hypot(np.maximum(0, np.maximum(-nodes[:, 0], nodes[:, 0] - width)),
                   np.maximum(0, np.maximum(-nodes[:, 1], nodes[:, 1] - height)))
    x, y = nodes[int(np.argmax(out))]
    return np.array(tuple(space_matrix(say).map(x, y)))


def _touches(say: svg.Callout, target: svg.Element) -> None:
    """The tip lies on *target*'s outline: some points just around it are inside, some outside."""
    tip = _tip(say)
    some, every = _reach(target, tip, 0.05)
    assert some and not every, f"tip {tip} is not on the outline"


@pytest.fixture(autouse=True)
def _touching() -> Iterator[None]:
    """Draw every test with tips touching their targets (layouts measure with the theme in effect)."""
    with TOUCHING:
        yield


def _sheet(theme: svg.Theme = TOUCHING) -> svg.Document:
    return svg.Document(480, 400, theme=theme)


class TestTailMeetsTheOutline:
    @pytest.mark.parametrize("kind", TARGETS)
    @pytest.mark.parametrize("shape", SHAPES)
    def test_every_kind_of_target(self, kind: str, shape: str) -> None:
        doc = _sheet()
        target = TARGETS[kind](doc)
        say = doc.add(svg.Callout("Look", shape=shape, target=target))
        doc.to_string()
        _touches(say, target)

    @pytest.mark.parametrize("kind", ("rounded rect", "circle", "polygon", "path", "turned rect", "nested group"))
    @pytest.mark.parametrize("side", ("left", "top-right", "bottom", "right"))
    def test_from_every_side(self, kind: str, side: str) -> None:
        doc = _sheet()
        target = TARGETS[kind](doc)
        place = {"left": (10, 180), "top-right": (390, 10), "bottom": (260, 340), "right": (420, 190)}[side]
        say = doc.add(svg.Callout("Here", target=target)).translate(*place)
        doc.to_string()
        _touches(say, target)

    def test_the_gap_leaves_the_tip_just_off_the_outline(self) -> None:
        with DEFAULT:
            doc = _sheet(DEFAULT)
            target = _diamond(doc)
            say = doc.add(svg.Callout("Close", target=target))
            doc.to_string()
            tip = _tip(say)
        gap = DEFAULT.dimensions["callout.target_gap"]
        assert not _inside(target, tip)
        assert _reach(target, tip, gap + 0.05)[0]
        box = target.bbox
        assert tip[0] > box.x + 4 and tip[1] > box.y + 4, "the tip reached into the diamond's empty box corner"

    @pytest.mark.parametrize("turn", (0, 30, 90, 145))
    @pytest.mark.parametrize("scale", (0.5, 1.0, 2.0))
    def test_turned_and_scaled_callouts(self, turn: float, scale: float) -> None:
        doc = _sheet()
        target = doc.ellipse(320, 220, 50, 30).rotate(turn / 3)
        say = doc.add(svg.Callout("Spin", target=target)).scale(scale).rotate(turn).translate(60, 60)
        doc.to_string()
        _touches(say, target)

    @pytest.mark.parametrize("layout", ("hstack", "vstack", "grid"))
    def test_targets_and_callouts_inside_layouts(self, layout: str) -> None:
        doc = _sheet()
        shapes = [svg.circle(0, 0, 20), svg.polygon([(0, -25), (25, 0), (0, 25), (-25, 0)]),
                  svg.rect(0, 0, 50, 30, rx=12).rotate(20), svg.paths.star(0, 0, 22)]
        holder = {"hstack": lambda: svg.HStack(*shapes, gap=40), "vstack": lambda: svg.VStack(*shapes, gap=30),
                  "grid": lambda: svg.Grid(*shapes, columns=2, gap=40)}[layout]()
        doc.add(holder).translate(230, 40)
        notes = doc.add(svg.VStack(*(svg.Callout(f"#{index}", target=shape) for index, shape in enumerate(shapes)),
                                   gap=30)).translate(10, 20)
        doc.to_string()
        for say, shape in zip(notes, shapes, strict=True):
            _touches(cast("svg.Callout", say), shape)

    @pytest.mark.parametrize("theme", svg.themes.list())
    def test_every_theme(self, theme: str) -> None:
        look = svg.themes.get(theme).replace(name=f"{theme}-touching", dimensions={"callout.target_gap": 0})
        with look:
            doc = _sheet(look)
            target = doc.paths.star(320, 220, 40)
            say = doc.add(svg.Callout("Themed", target=target))
            doc.to_string()
            _touches(say, target)

    def test_follows_a_moved_target_onto_its_new_outline(self) -> None:
        doc = _sheet()
        target = _diamond(doc)
        say = doc.add(svg.Callout("Follow", target=target))
        doc.to_string()
        target.translate(-200, 80).rotate(30)
        doc.to_string()
        _touches(say, target)

    def test_a_ring_aimed_through_its_hole_takes_the_nearest_edge(self) -> None:
        doc = _sheet()
        ring = doc.path("M260 200 a40 40 0 1 0 80 0 a40 40 0 1 0 -80 0 Z M285 200 a15 15 0 1 1 30 0 "
                        "a15 15 0 1 1 -30 0 Z", fill_rule="evenodd")
        say = doc.add(svg.Callout("Ring", target=ring))
        doc.to_string()
        tip = _tip(say)
        assert math.hypot(tip[0] - 300, tip[1] - 200) == pytest.approx(40, abs=0.1)


class TestSavedAndReopened:
    @staticmethod
    def _reopen(doc: svg.Document) -> svg.Document:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            return svg.Document.from_string(doc.to_string())

    @staticmethod
    def _callouts(doc: svg.Document) -> list[svg.Callout]:
        return [node for node in doc.root.iter() if isinstance(node, svg.Callout)]

    @pytest.mark.parametrize("kind", TARGETS)
    def test_the_target_is_saved_and_the_tail_comes_back(self, kind: str) -> None:
        doc = _sheet()
        target = TARGETS[kind](doc)
        say = doc.add(svg.Callout("Saved", target=target))
        drawn = say.parts.bubble.d
        assert _present(say.to_params())["target"] is target
        assert "&quot;target&quot;:{&quot;$ref&quot;:" in doc.to_string()
        again = self._reopen(doc)
        opened, = self._callouts(again)
        assert opened.target is not None and opened.target.id == target.id
        assert opened.target.root is again.root
        assert np.allclose(opened.parts.bubble.d.nodes, drawn.nodes, atol=1e-3)

    def test_a_reopened_callout_follows_its_target(self) -> None:
        doc = _sheet()
        _diamond(doc)
        doc.add(svg.Callout("Saved", target=doc.root[-1]))
        again = self._reopen(doc)
        opened, = self._callouts(again)
        assert is_follower(opened)
        target = _present(opened.target)
        target.translate(-150, 0)
        again.to_string()
        _touches(opened, target)

    @pytest.mark.parametrize("order", ("target first", "callout first"))
    def test_a_target_that_is_a_component_itself(self, order: str) -> None:
        doc = _sheet()
        card = svg.HStack(svg.circle(0, 0, 20), svg.Text("Card"), gap=8, padding=10, fill="surface",
                          corner_radius=12).translate(250, 180)
        say = svg.Callout("That one", target=card)
        for item in ((card, say) if order == "target first" else (say, card)):
            doc.add(item)
        drawn = str(say.parts.bubble.d)
        again = self._reopen(doc)
        opened = next(node for node in self._callouts(again) if node.id == say.id)
        stack = next(node for node in again.root.iter() if isinstance(node, svg.HStack))
        assert opened.target is stack
        assert str(opened.parts.bubble.d) == drawn

    def test_a_callout_pointing_at_another_callout(self) -> None:
        doc = _sheet()
        first = doc.add(svg.Callout("First", target=_diamond(doc)))
        second = doc.add(svg.Callout("Second", target=first)).translate(20, 300)
        drawn = str(second.parts.bubble.d)
        again = self._reopen(doc)
        opened = {node.id: node for node in self._callouts(again)}
        assert opened[second.id].target is opened[first.id]
        assert str(opened[second.id].parts.bubble.d) == drawn

    @pytest.mark.filterwarnings("ignore::svgwriter.errors.FollowWarning")
    def test_a_target_left_out_of_the_document_saves_plain_with_a_note(self) -> None:
        doc = _sheet()
        stray = svg.circle(300, 200, 20)
        doc.add(svg.Callout("Lost", target=stray))
        with pytest.warns(svg.errors.ComponentWarning, match="not in the same document"):
            text = doc.to_string()
        assert 'svgwriter:component="callout"' not in text and 'svgwriter:component="text_block"' in text

    def test_a_damaged_link_opens_plain(self) -> None:
        doc = _sheet()
        target = doc.circle(300, 200, 20, id="dot")
        doc.add(svg.Callout("Gone", target=target))
        text = doc.to_string().replace("&quot;$ref&quot;:&quot;dot&quot;", "&quot;$ref&quot;:&quot;nothing&quot;")
        assert "nothing" in text
        with pytest.warns(svg.errors.ComponentWarning):
            again = svg.Document.from_string(text)
        assert not self._callouts(again)


class TestClonesFollow:
    def test_a_cloned_callout_follows_the_same_target(self) -> None:
        doc = _sheet()
        target = _diamond(doc)
        say = doc.add(svg.Callout("One", target=target))
        twin = doc.add(say.clone()).translate(0, 300)
        assert is_follower(twin) and twin.target is target
        target.translate(-120, 0)
        doc.to_string()
        _touches(twin, target)

    def test_a_cloned_group_points_at_its_own_copy(self) -> None:
        doc = _sheet()
        sheet = doc.add(svg.Group())
        target = sheet.add(svg.circle(300, 200, 30))
        sheet.add(svg.Callout("Mine", target=target))
        copy = doc.add(sheet.clone()).translate(0, 0)
        moved_target, twin = copy[0], copy[1]
        assert twin.target is moved_target and is_follower(twin)
        moved_target.translate(-200, 100)
        doc.to_string()
        _touches(cast("svg.Callout", twin), moved_target)
        _touches(cast("svg.Callout", sheet[1]), target)

    def test_a_cloned_connector_follows_and_keeps_its_own_ends(self) -> None:
        doc = _sheet()
        a, b, c = doc.circle(40, 40, 20), doc.circle(300, 40, 20), doc.circle(300, 300, 20)
        wire = doc.line(a, b)
        twin = doc.add(wire.clone())
        assert is_follower(twin)
        twin.target = c
        assert wire.target is b and twin.target is c
        a.translate(0, 100)
        for line in (wire, twin):
            x, y = line.d.nodes[0]
            assert math.hypot(x - 40, y - 140) == pytest.approx(20, abs=0.02)
        assert twin.d.nodes[-1].tolist() != wire.d.nodes[-1].tolist()

    def test_a_cloned_keep_placement_follows_the_copy(self) -> None:
        group = svg.Group()
        anchor = group.add(svg.rect(0, 0, 20, 20))
        badge = group.add(svg.circle(0, 0, 4)).place(anchor.top_right, keep=True)
        copy = group.clone()
        assert is_follower(copy[1])
        copy[0].translate(50, 0)
        assert _present(copy[1].bbox).center.x == pytest.approx(70) and _present(badge.bbox).center.x == pytest.approx(20)

    def test_a_plain_copy_stops_following(self) -> None:
        doc = _sheet()
        doc.add(svg.Callout("Plain", target=doc.line(doc.circle(40, 40, 10), doc.circle(200, 40, 10))))
        plain = doc.root.plain()
        assert not any(is_follower(node) for node in plain.iter())
        doc.root[1].translate(10, 0)
        doc.to_string()


class TestParsedConnectorsFollow:
    def test_a_read_connector_follows_its_ends(self) -> None:
        doc = _sheet()
        a, b = doc.rect(0, 10, 20, 20), doc.ellipse(200, 20, 30, 15)
        doc.line(a, b)
        again = svg.Document.from_string(doc.to_string())
        wire = next(node for node in again.root.iter() if isinstance(node, svg.Connector))
        assert is_follower(wire) and _present(wire.source).id == a.id
        before = str(wire.d)
        _present(wire.target).translate(0, 100)
        assert str(wire.d) != before
        end = wire.d.nodes[-1]
        assert math.hypot((end[0] - 200) / 30, (end[1] - 120) / 15) == pytest.approx(1, abs=1e-3)

    def test_a_read_connector_keeps_its_line_until_an_end_moves(self) -> None:
        doc = _sheet()
        doc.line(doc.rect(0, 0, 20, 20), doc.rect(80, 0, 20, 20))
        text = doc.to_string().replace('d="M20 10 L80 10"', 'd="M20 10 L50 30 L80 10"')
        again = svg.Document.from_string(text)
        assert 'd="M20 10 L50 30 L80 10"' in again.to_string()

    def test_named_points_are_saved(self) -> None:
        doc = _sheet()
        a, b = doc.rect(0, 0, 40, 40), doc.rect(200, 100, 40, 40)
        doc.path(a, b, kind="elbow", start="bottom", end="left")
        again = svg.Document.from_string(doc.to_string())
        wire = next(node for node in again.root.iter() if isinstance(node, svg.Connector))
        assert (wire.start, wire.end, wire.kind) == ("bottom", "left", "elbow")
        _present(wire.target).translate(0, 50)
        assert wire.d.nodes[0].tolist() == [20.0, 40.0] and wire.d.nodes[-1].tolist() == [200.0, 170.0]
        assert "connector-start" not in wire.detach().to_string()


class TestConnectorsMeetOutlines:
    @pytest.mark.parametrize("kind", TARGETS)
    def test_a_line_ends_on_the_outline(self, kind: str) -> None:
        doc = _sheet()
        target = TARGETS[kind](doc)
        start = doc.circle(30, 380, 6)
        wire = doc.line(start, target)
        end = np.array(tuple(space_matrix(wire).map(*wire.d.nodes[-1])))
        some, every = _reach(target, end, 0.05)
        assert some and not every

