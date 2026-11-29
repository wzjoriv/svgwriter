import pytest

import svgwriter as svg


def test_roughen_is_repeatable_per_seed_and_keeps_paint():
    card = svg.rect(0, 0, 60, 30, fill="gold", stroke="black")
    one, two, other = card.roughen(seed=4), card.roughen(seed=4), card.roughen(seed=5)
    assert str(one.get("d")) == str(two.get("d")) != str(other.get("d"))
    assert one.get("fill") == "gold" and one.tag == "path"
    with pytest.raises(ValueError, match="segment must be positive"):
        card.roughen(0)


def test_dashed_cuts_the_outline_into_open_pieces():
    pieces = svg.line(0, 0, 30, 0, stroke="black").dash(10, 5)
    moves = sum(type(command).__name__ == "MoveTo" for command in pieces.get("d"))
    assert moves == 2
    with pytest.raises(ValueError, match="positive length"):
        svg.line(0, 0, 30, 0).dash(0)


def test_stamp_repeats_the_shape_and_checks_its_options():
    ticks = svg.line(0, 0, 100, 0, fill="black").stamp(svg.rect(-1, -3, 2, 6), 10)
    assert sum(type(command).__name__ == "MoveTo" for command in ticks.get("d")) == 10
    box = ticks.bbox
    assert box.width == pytest.approx(92, abs=1) and box.height == pytest.approx(6, abs=0.1)
    with pytest.raises(ValueError, match="orient"):
        svg.line(0, 0, 10, 0).stamp(svg.circle(0, 0, 1), 2, orient="spin")


def test_taper_fills_with_the_stroke_and_follows_its_widths():
    brush = svg.line(0, 0, 100, 0, stroke="navy").taper(0, 10, 0)
    assert str(brush.get("fill")) == "navy" and str(brush.get("stroke")) == "none"
    assert brush.bbox.height == pytest.approx(10, abs=0.5)
    point = svg.line(0, 0, 100, 0, stroke="red").path_effect("taper", lambda t: 8 * (1 - t))
    assert point.bbox.height == pytest.approx(8, abs=0.5)


def test_users_register_their_own_path_effects():
    @svg.registry.path_effect(fills=True)
    def thicken(data, *, width: float = 4) -> svg.PathData:
        return svg.path(data).stroked(width=width).get("d")

    try:
        assert "thicken" in svg.registry.path_effect.list()
        made = svg.line(0, 0, 50, 0, stroke="teal").path_effect("thicken", width=6)
        assert str(made.get("fill")) == "teal" and made.bbox.height == pytest.approx(6, abs=0.5)
    finally:
        svg.registry.path_effect.unregister("thicken")


def test_built_ins_are_listed_and_unknown_names_suggest():
    assert {"roughen", "dash", "stamp", "taper"} <= set(svg.registry.path_effect.list())
    with pytest.raises(Exception, match="taper"):
        svg.line(0, 0, 1, 0).path_effect("tapr")


@pytest.mark.parametrize(("name", "args", "options"), [
    ("roughen", (5, 2), {"seed": 3}),
    ("dash", (6, 4), {"offset": 1}),
    ("stamp", (svg.circle(0, 0, 2), 9), {"orient": "translate"}),
    ("taper", (1, 8, 1), {"samples": 16}),
])
def test_method_ops_and_preset_draw_the_same(name, args, options):
    line = svg.path("M0 0 C30 -20 60 20 90 0", stroke="black", fill="none")
    by_method = getattr(line, name)(*args, **options)
    by_preset = line.path_effect(name, *args, **options)
    by_accessor = getattr(line.path_effect, name)(*args, **options)
    by_ops = getattr(svg.ops, name)(line, *args, **options)
    assert str(by_method.d) == str(by_preset.d) == str(by_accessor.d) == str(by_ops)
    assert by_method.to_string() == by_preset.to_string()
    assert getattr(svg.path_effects, name) is getattr(svg.ops, name)


def test_ops_are_flat_and_the_nested_module_is_private():
    assert {"roughen", "dash", "stamp", "taper"} <= set(svg.ops.__all__)
    assert not hasattr(svg.ops, "path_effects")


@pytest.mark.parametrize(("name", "mm", "plain"), [
    ("roughen", {"segment": svg.mm(3), "deviation": svg.mm(1)}, {"segment": 3, "deviation": 1}),
    ("dash", (svg.mm(2), svg.mm(1)), (2, 1)),
    ("stamp", (svg.circle(0, 0, 0.5), svg.mm(4)), (svg.circle(0, 0, 0.5), 4)),
    ("taper", (svg.mm(0.5), svg.mm(2)), (0.5, 2)),
])
def test_lengths_resolve_in_page_units_before_and_after_joining_a_page(name, mm, plain):
    def draw(values, parent=None):
        shape = svg.rect(5, 5, 20, 10, stroke="black") if parent is None else parent.rect(5, 5, 20, 10, stroke="black")
        if isinstance(values, dict):
            return getattr(shape, name)(**values)
        return getattr(shape, name)(*values)

    doc = svg.Document(size="a4")
    expected = str(draw(plain, doc).d)
    assert str(draw(mm, doc).d) == expected                         # applied on the page
    assert str(doc.add(draw(mm)).d) == expected                     # applied first, rescaled on adoption
    group = svg.group()
    late = group.add(draw(mm))
    doc.add(group)
    assert str(late.d) == expected                                  # adopted through a parent


def test_defaults_are_css_pixels_and_keep_their_size_on_a_mm_page():
    doc = svg.Document(size="a4")
    on_page = doc.add(svg.line(0, 0, 50, 0, stroke="black").dash())
    px = svg.px(6).to(svg.Unit.MM).value
    assert str(on_page.d) == str(doc.add(svg.line(0, 0, 50, 0, stroke="black").dash(svg.px(6), svg.px(4))).d)
    assert on_page.d[1].x == pytest.approx(px, abs=1e-3)
    plain = svg.Document(100, 20).add(svg.line(0, 0, 50, 0, stroke="black").dash())
    assert plain.d[1].x == pytest.approx(6)
