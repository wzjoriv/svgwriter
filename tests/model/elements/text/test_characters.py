from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter._internal._constants import DEFAULT_PRECISION
from svgwriter.model.elements.text import CharacterRange
from svgwriter.ops._text_ops import layout_glyphs

FONT = "Arial, DejaVu Sans, Liberation Sans, sans-serif"


def text(content: str = "Hello", **kwargs) -> svg.Text:
    return svg.Text(content, x=10, y=40, font_size=30, font_family=FONT, **kwargs)


class TestLayout:
    def test_per_character_lists(self) -> None:
        boxes = layout_glyphs("abc", FONT, 20, x=[0, 50], dx=[0, 0, 5], rotate=[10])
        assert boxes[1].x == 50 and boxes[2].x == pytest.approx(50 + boxes[1].advance + 5)
        assert [b.angle for b in boxes] == [10, 10, 10]

    def test_anchor_middle(self) -> None:
        boxes = layout_glyphs("ab", FONT, 20, x=[100], anchor="middle")
        width = boxes[-1].x + boxes[-1].advance - boxes[0].x
        assert boxes[0].x == pytest.approx(100 - width / 2)


class TestIndexing:
    def test_len_iter_getitem(self) -> None:
        t = text()
        assert len(t) == 5 and [g.char for g in t] == list("Hello") and t[-1].char == "o"
        with pytest.raises(IndexError, match="5 characters"):
            _ = t[5]

    def test_children_still_hold_runs(self) -> None:
        t = svg.Text("ab")
        t.span("cd", fill="red")
        assert t.characters == "abcd" and len(t.children) == 2 and len(t) == 4

    def test_translate_moves_only_that_glyph(self) -> None:
        t = text()
        before = [g.position for g in t]
        t[2].translate(0, -10)
        after = [g.position for g in t]
        assert after[2].y == before[2].y - 10
        others = [c for i, p in enumerate(after) if i != 2 for c in p]
        assert others == pytest.approx([c for i, p in enumerate(before) if i != 2 for c in p])
        assert 'dy="0 0 -10 10"' in str(t)

    def test_translate_last_and_undo_cleans_up(self) -> None:
        t = text()
        t[-1].translate(5)
        assert t.dx == (0, 0, 0, 0, 5)
        t[-1].translate(-5)
        assert not t.has("dx")

    def test_rotate_only_one(self) -> None:
        t = text()
        t[1].rotate(45)
        assert [g.angle for g in t] == [0, 45, 0, 0, 0] and t.rotate_ == (0, 45, 0)
        t[1].rotate(-45)
        assert not t.has("rotate")

    def test_rotate_respects_repeating_last_value(self) -> None:
        t = text(rotate=10)
        t[0].rotate(5)
        assert [g.angle for g in t] == [15, 10, 10, 10, 10]

    def test_scale_points_to_glyphs(self) -> None:
        with pytest.raises(TypeError, match=r"text.glyphs\(\)\[3\]"):
            text()[3].scale(1.5)

    def test_outline_follows_glyph_edits(self) -> None:
        t = text()
        box = t.exact_bbox
        t[0].translate(0, -20)
        assert t.exact_bbox.y < box.y - 15

    def test_glyph_bounds_and_to_path(self) -> None:
        t = text(fill="navy").translate(100, 0)
        b = t[0].bbox
        assert b is not None and b.x > 100
        p = t[0].to_path()
        assert p.get("fill") is not None and p.exact_bbox == pytest.approx(tuple(b), abs=0.5)


class TestGlyphGroup:
    def test_one_path_per_character_aligned(self) -> None:
        t = text("a b", fill="red").rotate(5)
        g = t.glyphs()
        assert len(g) == 3 and len(g[1].d) == 0 and str(g.matrix) == str(t.matrix)
        assert len(t.glyphs(skip_blank=True)) == 2

    def test_glyphs_transform_freely(self) -> None:
        g = text().glyphs()
        g[3].scale(1.5)
        assert g[3].bbox.width > text().glyphs()[3].bbox.width * 1.4

    def test_rendered_text_follows_edits(self) -> None:
        doc = svg.Document(200, 60)
        t = doc.add(text())
        plain = svg.ops.rasterize(doc).copy()
        t[0].translate(0, -15)
        assert (svg.ops.rasterize(doc) != plain).any()


class TestTSpans:
    def test_tspan_font_and_position_apply(self) -> None:
        t = svg.Text("ab", x=0, y=20, font_size=10, font_family=FONT)
        t.span("cd", font_size=40, dy=5)
        boxes = t.glyph_boxes()
        assert [b.char for b in boxes] == list("abcd") and boxes[2].y == 25 and boxes[3].y == 25
        assert boxes[2].advance > 2 * boxes[0].advance

    def test_innermost_positioning_wins(self) -> None:
        t = svg.Text(x=[0, 100], y=20, font_family=FONT)
        t.span("ab", x=[50])
        assert [b.x for b in t.glyph_boxes()][:1] == [50]

    def test_whitespace_collapses_across_runs(self) -> None:
        t = svg.Text("\n   a  ", font_family=FONT)
        t.span("  b\t")
        assert t.characters == "a b"

    def test_preserve(self) -> None:
        t = svg.Text(" a\tb ", xml_space="preserve")
        assert t.characters == " a b "

    def test_runs_and_glyph_styles_follow_tspans(self) -> None:
        t = svg.Text("ab", x=0, y=20, fill="black", font_family=FONT)
        t.span("cd", fill="red")
        runs = t.run_outlines()
        assert len(runs) == 2 and str(runs[1].get("fill")) == "red" and str(runs[0].get("fill")) == "black"
        assert str(t.glyphs()[3].get("fill")) == "red"

    def test_tspan_color_renders(self) -> None:
        doc = svg.Document(120, 40)
        t = doc.text("aa", x=0, y=30, font_size=30, fill="black", font_family=FONT)
        t.span("WW", fill="red")
        pixels = svg.ops.rasterize(doc, background="white")
        reds = (pixels[..., 0] > 0.8) & (pixels[..., 1] < 0.2)
        assert reds[:, 40:].any() and not reds[:, :25].any()


class TestRanges:
    def test_slice_basics(self) -> None:
        t = text("Hello world")
        rng = t[6:]
        assert rng.chars == "world" and len(rng) == 5 and [g.char for g in rng] == list("world")
        assert type(t[::2]).__name__ == "CharacterSelection"

    def test_translate_range_moves_only_it(self) -> None:
        t = text("Hello world")
        before = [g.position.y for g in t]
        t[6:11].translate(0, -5)
        after = [g.position.y for g in t]
        assert after[6:] == [y - 5 for y in before[6:]] and after[:6] == before[:6]
        t[0:2].translate(3)
        assert t[2].position.x == pytest.approx(text("Hello world")[2].position.x)

    def test_rotate_range(self) -> None:
        t = text()
        t[1:3].rotate(30)
        assert [g.angle for g in t] == [0, 30, 30, 0, 0]

    def test_styling_wraps_in_tspan_and_keeps_characters(self) -> None:
        t = text("Hello world")
        t[6:11].fill = "red"
        assert t.characters == "Hello world" and isinstance(t.children[1], svg.TSpan)
        assert str(t.children[1].get("fill")) == "red" and t[6].char == "w"
        span = t[0:5].wrap(font_weight="bold")
        assert span.text_content == "Hello" and t.children[0] is span

    def test_several_properties_on_one_range_share_one_tspan(self) -> None:
        t = svg.Text("Hello world")
        t[6:].font_family = "Georgia"
        t[6:].font_weight = "bold"
        t[6:].font_kerning = "none"
        t[6:8].fill = "red"
        t[6:8].stroke = "blue"
        assert str(t) == ('<text>Hello <tspan font-family="Georgia" font-weight="bold" style="font-kerning:none">'
                          '<tspan fill="red" stroke="blue">wo</tspan>rld</tspan></text>')

    def test_selection_runs_reuse_their_tspans(self) -> None:
        t = svg.Text("Hello")
        t[[0, 4]].fill = "red"
        t[[0, 4]].font_variant_ligatures = "none"
        assert str(t).count("<tspan") == 2 and str(t).count("font-variant-ligatures:none") == 2

    def test_wrap_errors(self) -> None:
        t = text("Hello world")
        t[6:11].fill = "red"
        with pytest.raises(ValueError, match="crosses"):
            t[3:8].fill = "blue"
        with pytest.raises(ValueError, match="empty"):
            t[2:2].wrap(fill="red")
        with pytest.raises(AttributeError):
            t[0:2].nonsense = 1

    def test_range_bounds_and_path(self) -> None:
        t = text("Hello world")
        b = t[6:].bbox
        assert b is not None and b.x > t[0:5].bbox.x + 20
        assert t[6:].to_path().exact_bbox == pytest.approx(tuple(b), abs=0.5)

    def test_range_scale_hint(self) -> None:
        with pytest.raises(TypeError, match=r"glyphs\(\)\[1:3\]"):
            text()[1:3].scale(2)


class TestGraphemeClusters:
    def test_combining_marks_emoji_and_flags_are_one_character(self) -> None:
        family = "\U0001f469‍\U0001f469‍\U0001f467"
        flag = "\U0001f1fa\U0001f1f8"
        t = svg.text(f"é{family}{flag}1️⃣!", x=0, y=20)
        assert [c.char for c in t] == ["é", family, flag, "1️⃣", "!"]
        assert len(t) == 5 and t[1].index == 1 and t[-1].char == "!"
        assert t[1:3].chars == family + flag

    def test_two_flags_split_between_pairs(self) -> None:
        t = svg.text("\U0001f1fa\U0001f1f8\U0001f1eb\U0001f1f7", x=0, y=10)
        assert len(t) == 2

    def test_cluster_handles_edit_the_code_point_lists(self) -> None:
        t = svg.text("éx", x=0, y=10)
        t[1].translate(5, 0)
        assert t.get("dx") is not None and len(t) == 2


class TestTextPath:
    def _text(self, offset=0):
        doc = svg.Document(220, 120)
        line = doc.define(svg.path(id="line").move_to(0, 50).line_to(200, 50))
        text = doc.text(font_size=10)
        text.add(svg.TextPath("abc", href=line, start_offset=offset))
        return text

    def test_glyphs_sit_on_the_path(self) -> None:
        boxes = self._text().glyph_boxes()
        assert len(boxes) == 3 and all(box.y == pytest.approx(50) for box in boxes)

    def test_vertical_path_turns_glyphs(self) -> None:
        doc = svg.Document(100, 300)
        down = doc.define(svg.path(id="down").move_to(50, 0).line_to(50, 300))
        text = doc.text(font_size=10)
        text.add(svg.TextPath("ab", href=down))
        assert text.glyph_boxes()[0].angle == pytest.approx(90)

    def test_start_offset_percent_and_overflow_hidden(self) -> None:
        assert self._text("50%").glyph_boxes()[0].x == pytest.approx(100, abs=1)
        assert not len(self._text(199).glyph_boxes()[-1].outline)


class TestSelections:
    def test_lists_masks_and_steps_pick_runs(self):
        t = svg.text("Hello world", x=0, y=20)
        assert t[[0, 1, 4]].chars == "Heo" and len(t[[0, 1, 4]].ranges) == 2
        assert t[[c == "o" for c in "Hello world"]].chars == "oo"
        assert t[::2].chars == "Hlowrd" and t[[-1, 0]].chars == "Hd"

    def test_setting_an_attribute_styles_every_run(self):
        t = svg.text("Hello", x=0, y=20)
        t[[0, 1, 4]].fill = "red"
        assert str(t) == '<text x="0" y="20"><tspan fill="red">He</tspan>ll<tspan fill="red">o</tspan></text>'

    def test_numpy_masks_and_scalars(self):
        np = pytest.importorskip("numpy")
        t = svg.text("abcd", x=0, y=20)
        assert t[np.array([True, False, False, True])].chars == "ad" and t[np.int64(2)].char == "c"

    def test_bad_masks_and_indices(self):
        t = svg.text("abc", x=0, y=20)
        with pytest.raises(IndexError, match="one bool per character"):
            _ = t[[True, False]]
        with pytest.raises(IndexError, match="out of range"):
            _ = t[[0, 7]]


class TestRangeAccessors:
    def test_animate_moves_the_range_onto_its_layer(self):
        doc = svg.Document(200, 40)
        line = doc.text("Hello world", x=0, y=30)
        motion = line[6:11].animate.fade_in(1).spin(2)
        word = line[6:11]
        assert isinstance(word, CharacterRange) and motion.element is word.isolate()
        assert [child.tag for child in motion.element.children if not isinstance(child, str)][-2:] == [
            "animate", "animateTransform"]
        assert not any(getattr(child, "tag", "").startswith("anim") for child in line.children)

    @pytest.mark.parametrize("pick", [slice(0, 4), [0, 1, 2, 3], slice(6, 11)])
    def test_transform_presets_pivot_on_the_range(self, pick):
        line = text("Hello world")
        expected = line[pick].bbox.center
        line[pick].animate.spin(4)
        first, last = (pick.start, pick.stop) if isinstance(pick, slice) else (pick[0], pick[-1] + 1)
        layer = line[first:last].isolate()
        spin = layer.children[-1]
        whole = line.clone().local_bbox
        assert isinstance(spin, svg.Element) and whole is not None
        cx, cy = (float(v) for v in str(spin.get("from")).split()[1:])
        written = 0.5 * 10 ** -DEFAULT_PRECISION
        assert (cx, cy) == pytest.approx((expected.x, expected.y), abs=written)
        assert layer.anchor == pytest.approx(expected)
        assert layer.anchor != pytest.approx(whole.center)

    def test_wipe_covers_only_the_range(self):
        line = text("Hello world")
        word = line[6:11]
        assert isinstance(word, CharacterRange)
        box = word.bbox
        assert box is not None
        layer = word.animate.wipe_in("left", 1).element
        clip = layer.get("clip-path")
        assert clip is not None
        rect = clip.element.children[0]
        assert float(rect.get("x")) == pytest.approx(box.x, abs=1e-3)

    def test_interact_reaches_only_the_range(self):
        doc = svg.Document(200, 40)
        line = doc.text("Hello world", x=0, y=30)
        layer = line[0:5].interact.hover(fill="tomato")
        assert isinstance(layer, svg.Text)
        hello = line[0:5]
        assert isinstance(hello, CharacterRange) and layer is hello.isolate() and layer is not line
        assert f"#{layer.id}:hover {{ fill:tomato !important }}" in doc.to_string()

    def test_path_effect_reshapes_the_outline_and_leaves_the_text(self):
        line = svg.text("Hello world", x=0, y=30, font_size=20)
        before = str(line)
        path = line[0:5].path_effect.roughen(seed=1)
        assert path.tag == "path" and str(line) == before
        assert line[0:5].path_effect("dash", 2, 1).tag == "path"

    def test_accessors_work_before_the_text_joins_a_document(self):
        line = svg.text("Hello world", x=0, y=30)
        layer = line[6:11].effect.neon(animate=False)
        assert isinstance(layer, svg.Text)
        line[6:11].animate.fade_in(1)
        doc = svg.Document(200, 40)
        doc.add(line)
        assert layer.parent is line.parent and layer.children[-1].tag == "animate"

    def test_clones_do_not_share_pending_layers(self):
        line = svg.text("Hello world", x=0, y=30)
        line[0:5].effect.neon(animate=False)
        copy = line.clone()
        doc = svg.Document(200, 40)
        doc.add(copy)
        assert len(doc.root.find_all(svg.Text)) == 1

    def test_insert_places_the_layer_after_its_text(self):
        doc = svg.Document(200, 40)
        group = doc.group(svg.rect(0, 0, 1, 1))
        line = svg.text("abcdef", x=0, y=20)
        layer = line[1:3].animate.fade_in(1).element
        group.insert(0, line)
        assert group.children[:2] == [line, layer]


class TestPathsOfIsolatedCharacters:
    def test_a_range_path_is_visible_after_its_characters_were_isolated(self):
        doc = svg.Document(320, 60)
        line = doc.text("into the cold night", x=10, y=40, font_size=28)
        line[[0, 1, 2, 3]].animate.spin(4)
        assert line[0:4].path_effect.roughen(seed=1).get("visibility") is None
        assert line[[0, 2]].to_path().get("visibility") is None
        assert line[0].to_path().get("visibility") is None

    def test_the_authors_hidden_span_stays_hidden(self):
        line = text("ab")
        line.span("cd", visibility="hidden")
        line[0:1].isolate()
        assert line[2:4].to_path().get("visibility") == "hidden"


class TestSelectionAccessors:
    def test_animate_runs_on_every_run(self):
        doc = svg.Document(200, 40)
        line = doc.text("Hello world", x=0, y=30)
        picked = line[[0, 6]]
        assert picked.animate.fade_in(1).motions[0].element is line[0:1].isolate()
        assert [line[0:1].isolate().children[-1].tag, line[6:7].isolate().children[-1].tag] == ["animate"] * 2
        assert picked.animate("spin", 2) is not None
        assert "fade_in" in dir(picked.animate)

    def test_interact_returns_the_selection(self):
        doc = svg.Document(200, 40)
        line = doc.text("Hello world", x=0, y=30)
        picked = line[[0, 6]]
        assert picked.interact.hover(fill="tomato") is picked
        assert doc.to_string().count("fill:tomato") == 2

    def test_path_effect_and_to_path(self):
        line = svg.text("Hello", x=0, y=20, fill="red")
        assert line[[0, 4]].to_path().get("fill") == "red"
        assert line[[0, 4]].path_effect.roughen(seed=1).tag == "path"
        with pytest.raises(ValueError, match="empty"):
            line[[False] * 5].to_path()


def _shown(text):
    from svgwriter.model.elements.text._textlayout import collect

    return "".join(c.char if not any(str(e.get("visibility", "")) == "hidden" for e in c.chain) else "_"
                   for c in collect(text))


@pytest.mark.parametrize("placed", [True, False])
def test_overlapping_ranges_split_the_characters_later_wins(placed):
    doc = svg.Document(200, 50)
    line = svg.text("hello world", x=0, y=20)
    if placed:
        doc.add(line)
    first = line[0:5].isolate()
    second = line[3:8].isolate()
    if not placed:
        doc.add(line)
    assert _shown(first) == "hel________"
    assert _shown(second) == "___lo wo___"
    assert _shown(line) == "________rld"
