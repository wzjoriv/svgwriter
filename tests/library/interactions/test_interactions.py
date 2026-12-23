import inspect
import re

import pytest

import svgwriter as svg


def test_builtins_are_registered_and_listed():
    assert {"button", "highlight"} <= set(svg.registry.interaction.list())
    assert "button" in dir(svg.rect(0, 0, 1, 1).interact)


def test_button_adds_a_hover_style_and_a_press_flash():
    doc = svg.Document(width=60, height=30)
    key = doc.rect(5, 5, 50, 20).interact.button(hover_opacity=0.5)
    text = doc.to_string()
    assert f"#{key.id}:hover {{ opacity:0.5 !important }}" in text
    assert re.search(rf'begin="{key.id}\.mousedown"', text)


def test_user_interactions_register_and_chain():
    @svg.registry.interaction
    def wobble(element, *, angle: float = 5) -> None:
        element.animate.on("hover").rotate(angle, duration=0.2)

    try:
        doc = svg.Document(width=40, height=40)
        dot = doc.circle(20, 20, 10).interact.wobble(angle=8).interact.highlight()
        assert dot.tag == "circle" and f"{dot.id}.mouseover" in doc.to_string()
    finally:
        svg.registry.interaction.unregister("wobble")


def test_unknown_interactions_suggest_a_name():
    with pytest.raises(AttributeError, match="did you mean 'button'"):
        svg.rect(0, 0, 1, 1).interact.buton()


def test_raw_svg_events_are_accepted():
    doc = svg.Document(width=40, height=40)
    dot = doc.circle(20, 20, 10)
    dot.animate.on("mousemove").fade_out(0.3)
    assert f'begin="{dot.id}.mousemove"' in doc.to_string()
    with pytest.raises(ValueError, match="unknown event 'doubletap'"):
        dot.animate.on("doubletap")


def test_hover_takes_typed_presentation_keywords():
    import inspect

    parameters = inspect.signature(svg.rect(0, 0, 1, 1).interact.hover).parameters
    assert {"fill", "stroke", "stroke_width", "opacity", "fill_opacity", "stroke_opacity", "filter"} <= set(parameters)
    doc = svg.Document(width=20, height=20)
    dot = doc.circle(10, 10, 5).interact.hover(fill="red", stroke_width=2, visibility="hidden")
    text = doc.to_string()
    assert f"#{dot.id}:hover {{ fill:red !important;stroke-width:2 !important;visibility:hidden !important }}" in text
    assert "stroke:" not in text


def _hovered(doc, point, key):
    frame = doc.snapshot(1, events=[(point, "mouseover", 0.5)])
    return next(node for node in frame.root.iter() if node.get("id") == key).get("fill") == "tomato"


def test_hover_hit_testing_follows_translate():
    doc = svg.Document(200, 100)
    doc.rect(0, 0, 40, 20, id="b", fill="teal").translate(100, 50).interact.hover(fill="tomato")
    assert _hovered(doc, (120, 60), "b") and not _hovered(doc, (10, 10), "b")


def test_hover_hit_testing_follows_align():
    doc = svg.Document(200, 100)
    doc.circle(10, 10, 5, id="c", fill="teal").align((150, 50)).interact.hover(fill="tomato")
    assert _hovered(doc, (150, 50), "c") and not _hovered(doc, (10, 10), "c")


def test_hover_hit_testing_follows_nested_groups_and_view_boxes():
    doc = svg.Document(200, 100)
    outer = doc.group().translate(50, 0).scale(2)
    dot = outer.group().translate(10, 10).circle(0, 0, 5, id="d", fill="teal", stroke="black", stroke_width=2)
    dot.rotate(45).interact.hover(fill="tomato")
    assert _hovered(doc, (70, 20), "d") and _hovered(doc, (81, 20), "d") and not _hovered(doc, (84, 20), "d")
    assert not _hovered(doc, (10, 10), "d")
    view = doc.add(svg.Svg(x=0, y=50, width=100, height=50, view_box="0 0 10 5"))
    view.rect(0, 0, 1, 1, id="v", fill="teal").translate(2, 2).interact.hover(fill="tomato")
    assert _hovered(doc, (25, 75), "v") and not _hovered(doc, (5, 55), "v")



OPTIONS = {"hover": {"fill": "tomato"}, "halo": {"color": "gold"}, "underline": {"color": "navy"}}


def _options(name, doc):
    if name == "reveal":
        return {"target": doc.text("tip", x=10, y=55)}
    if name == "scrub":
        return {"track": doc.rect(10, 50, 60, 4), "duration": 2}
    return OPTIONS.get(name, {})


@pytest.mark.parametrize("name", sorted(svg.registry.interaction.list()))
def test_every_interaction_is_typed_and_reacts_to_the_pointer(name):
    from svgwriter.model.elements._accessors import Interactions

    assert name in Interactions.__dict__ or f"{name} = _preset(_interactions.{name})" in inspect.getsource(Interactions)
    doc = svg.Document(width=80, height=60)
    card = doc.rect(10, 10, 40, 30, id="card", fill="teal")
    assert getattr(card.interact, name)(**_options(name, doc)) is card
    text = doc.to_string()
    assert ("#card:hover" in text or 'begin="card.mouseover"' in text or 'begin="card.mousedown"' in text
            or 'begin="card_stop0.click' in text)


@pytest.mark.parametrize("name", ["elevate", "brighten", "halo", "lift"])
def test_filtered_hovers_show_their_filter_only_under_the_pointer(name):
    doc = svg.Document(width=60, height=60)
    getattr(doc.circle(30, 30, 12, id="dot", fill="teal").interact, name)()
    text = doc.to_string()
    rule = re.search(r"#dot:hover \{ filter:url\(#([\w-]+)\) !important", text)
    assert rule is not None
    filter_id = rule[1]
    assert f'<filter id="{filter_id}"' in text
    assert doc.snapshot(1)["dot"].get("filter") is None
    assert str(doc.snapshot(1, events=[("dot", "mouseover", 0.5)])["dot"].get("filter")) == f"url(#{filter_id})"


@pytest.mark.parametrize(("name", "moved"), [
    ("lift", lambda box: box.y < 20),
    ("zoom", lambda box: box.width > 40),
    ("tilt", lambda box: box.width > 40 and box.height > 40),
])
def test_moving_hovers_hold_while_the_pointer_is_over_and_settle_back(name, moved):
    doc = svg.Document(width=80, height=80)
    getattr(doc.rect(20, 20, 40, 40, id="card", fill="teal").interact, name)()
    events = [((40, 40), "mouseover", 0.5), ((40, 40), "mouseout", 3)]

    def box(t):
        return doc.snapshot(t, events=events)["card"].bbox

    rest = box(0.2)
    assert (rest.x, rest.y, rest.width, rest.height) == pytest.approx((20, 20, 40, 40))
    assert moved(box(1)) and moved(box(2.9))
    settled = box(4)
    assert (settled.x, settled.y, settled.width, settled.height) == pytest.approx((20, 20, 40, 40))


def test_underline_is_a_link_style():
    doc = svg.Document(width=80, height=30)
    doc.text("Read more", x=5, y=20, id="more").interact.underline()
    assert "#more:hover { text-decoration:underline !important }" in doc.to_string()


def test_reveal_shows_the_target_only_while_the_pointer_is_over_the_trigger():
    doc = svg.Document(120, 60)
    tip = doc.text("Saves the file", x=10, y=55, id="tip", opacity=0.8)
    doc.rect(10, 10, 40, 20, id="save").interact.reveal(tip)

    def opacity(events):
        shown = doc.snapshot(1, events=events)["tip"].get("opacity")
        assert shown is not None
        return float(shown)

    assert opacity([]) == 0
    assert opacity([("save", "mouseover", 0.2)]) == pytest.approx(0.8)
    assert opacity([("save", "mouseover", 0.2), ("save", "mouseout", 0.5)]) == 0
    assert tip.get("pointer-events") == "none"
