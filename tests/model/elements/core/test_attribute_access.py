from __future__ import annotations

import pytest

import vecscript as vs
from tests.conftest import make


class TestAttributeAccess:
    def test_read_write_any_presentation_attribute(self) -> None:
        r = vs.Rect(0, 0, 1, 1)
        r.stroke_linejoin = "round"
        r.fill_opacity = 0.5
        assert r.stroke_linejoin == "round" and r.get("fill-opacity") == 0.5
        assert 'stroke-linejoin="round"' in str(r)

    def test_unset_known_attribute_reads_none(self) -> None:
        assert vs.Rect(0, 0, 1, 1).marker_end is None and vs.Circle(0, 0, 1).clip_rule is None

    def test_camel_case_and_prefixed(self) -> None:
        g = vs.LinearGradient()
        g.spread_method = "reflect"
        u = vs.Use()
        u.xlink_title = "t"
        assert g.get("spreadMethod") == "reflect" and u.get("xlink:title") == "t"

    def test_reserved_words_use_trailing_underscore(self) -> None:
        blur = vs.elements.FeGaussianBlur()
        blur.in_ = "SourceGraphic"
        assert blur.get("in") == "SourceGraphic" and blur.in_ == "SourceGraphic"

    def test_method_name_clash_uses_underscore(self) -> None:
        t = vs.Text("Hi", rotate=[10, 20])
        assert callable(t.rotate) and t.rotate_ is not None
        t.rotate_ = 5
        assert t.get("rotate") == 5

    def test_none_removes_and_del(self) -> None:
        r = vs.Rect(0, 0, 1, 1, fill="red")
        r.fill = None
        assert not r.has("fill")
        r.stroke_dashoffset = 3
        del r.stroke_dashoffset
        assert not r.has("stroke-dashoffset")

    def test_set_takes_keywords_and_none_removes(self) -> None:
        r = vs.Rect(0, 0, 1, 1, stroke="red", opacity=0.5)
        assert r.set(fill="blue", stroke=None) is r
        assert r.get("fill") == "blue" and not r.has("stroke") and r.get("opacity") == 0.5
        r.set("stroke-width", 2, fill_opacity=0.25, opacity=None)
        assert r.get("stroke-width") == 2 and r.get("fill-opacity") == 0.25 and not r.has("opacity")
        r.update(fill=None, stroke="green")
        assert r.get("fill") == "blue" and r.get("stroke") == "green"
        r.set(name="swatch")
        assert r.get("name") == "swatch"

    def test_set_without_a_value_says_how(self) -> None:
        with pytest.raises(TypeError, match=r"set\(fill=value\)"):
            vs.Rect(0, 0, 1, 1).set("fill")  # pyright: ignore[reportCallIssue]

    def test_typo_suggests(self) -> None:
        with pytest.raises(AttributeError, match="did you mean 'stroke_width'"):
            vs.Rect(0, 0, 1, 1).strok_width = 2
        with pytest.raises(AttributeError, match="no attribute"):
            _ = vs.Rect(0, 0, 1, 1).strok_width

    def test_unlisted_attribute_already_present_is_accessible(self) -> None:
        r = vs.Rect(0, 0, 1, 1)
        r.set("data-x", 1)
        assert r.data_x == 1

    def test_web_only_rejected(self) -> None:
        with pytest.raises((AttributeError, ValueError)):
            vs.Rect(0, 0, 1, 1).onclick = "x"


class TestKeywordChecking:
    def test_typo_in_constructor_suggests(self) -> None:
        with pytest.raises(TypeError, match="did you mean 'stroke_width'"):
            vs.Rect(0, 0, 1, 1, strok_width=2)
        with pytest.raises(AttributeError):
            vs.circle(0, 0, 1, fil="red")

    def test_custom_attributes_stay_possible(self) -> None:
        r = vs.Rect(0, 0, 1, 1, data_role="x", aria_label="box", attributes={"my-attr": 1})
        assert r.get("data-role") == "x" and r.get("aria-label") == "box" and r.get("my-attr") == 1

    def test_shortcuts_check_too(self) -> None:
        with pytest.raises(TypeError, match="did you mean 'opacity'"):
            vs.Document(10, 10).rect(0, 0, 1, 1, opactiy=0.5)


class TestReferences:
    def test_url_and_iri_point_at_the_element(self) -> None:
        g = vs.LinearGradient(id="g")
        assert g.url.svg_value() == "url(#g)" and g.iri.svg_value() == "#g"
        assert vs.Rect(0, 0, 1, 1).url.svg_value().startswith("url(#rect")

    def test_href_reads_an_xlink_elements_own_link(self) -> None:
        track = vs.Path("M0 0 L1 1", id="track")
        mpath = vs.MPath(track)
        assert str(mpath.href) == "#track" and mpath.id is None
        use = vs.Use()
        use.href = track
        assert str(use.get("xlink:href")) == "#track"
        assert vs.Image("photo.png").href == "photo.png"


class TestDeterministicIds:
    @staticmethod
    def build() -> vs.Document:
        doc = vs.Document(10, 10)
        doc.rect(0, 0, 5, 5, fill=vs.LinearGradient.horizontal("red", "blue"))
        doc.circle(5, 5, 2).clip(vs.circle(5, 5, 1))
        return doc

    def test_same_document_twice_in_one_process_is_identical(self) -> None:
        first, second = self.build().to_string(), self.build().to_string()
        assert first == second and 'id="linearGradient1"' in first and 'id="clipPath1"' in first

    def test_references_follow_renames(self) -> None:
        doc = self.build()
        gradient = doc.defs[0]
        gradient.id = "sky"
        assert 'fill="url(#sky)"' in doc.to_string()

    def test_clone_added_to_the_same_document_gets_a_new_id(self) -> None:
        doc = self.build()
        copy = doc.defs[0].clone()
        doc.defs += copy
        assert copy.id != doc.defs[0].id and len({e.id for e in doc.defs}) == len(doc.defs)

    def test_explicit_ids_are_kept(self) -> None:
        doc = vs.Document(10, 10)
        doc.rect(0, 0, 1, 1, fill=vs.LinearGradient(id="mine"))
        assert 'id="mine"' in doc.to_string()


def test_an_attribute_error_inside_a_property_surfaces_as_itself() -> None:
    class Badge(vs.Group):
        @property
        def label_width(self) -> float:
            return self.missing_helper()  # type: ignore[attr-defined]

    with pytest.raises(AttributeError) as raised:
        _ = Badge().label_width
    assert "missing_helper" in str(raised.value) and "label_width" not in str(raised.value)


def _renamed_keywords():
    layouts = [vs.VStack(), vs.HStack(), vs.Grid(columns=1), vs.Overlay(), vs.TextBlock("x"), vs.Callout("x"),
               vs.ui.Card("x")]
    for layout in layouts:
        for klass in type(layout).__mro__:
            for name, (attribute, _) in klass.__dict__.get("_parameters", {}).items():
                if attribute != name and not attribute.startswith("_"):
                    yield pytest.param(layout, name, attribute, id=f"{type(layout).__name__}.{name}")


@pytest.mark.parametrize(("layout", "name", "attribute"), list(_renamed_keywords()))
def test_assigning_a_keyword_stored_under_another_name_names_it(layout, name, attribute) -> None:
    before = getattr(layout, attribute)
    with pytest.raises(AttributeError, match=rf"the {name}= argument is stored as {attribute}: assign {attribute}"):
        setattr(layout, name, before)
    assert getattr(layout, attribute) == before
    setattr(layout, attribute, before)


@pytest.mark.parametrize(("make_layout", "keyword", "value", "attribute"), [
    (vs.VStack, "align", "end", "align_items"), (vs.HStack, "justify", "center", "justify_content"),
    (lambda: vs.TextBlock("x"), "align", "center", "text_align")])
def test_a_layout_keeps_its_align_method_after_a_wrong_assignment(make_layout, keyword, value, attribute) -> None:
    layout = make_layout()
    with pytest.raises(AttributeError):
        setattr(layout, keyword, value)
    assert callable(layout.align)
    setattr(layout, attribute, value)
    assert getattr(layout, attribute) == value


def test_assigning_any_element_method_is_refused(any_tag: str) -> None:
    element = make(any_tag)
    with pytest.raises(AttributeError, match=r"clone\(\) method; call it"):
        element.clone = None  # type: ignore[method-assign]
    assert callable(element.clone)


def test_a_method_that_is_also_an_attribute_points_to_set() -> None:
    rect = vs.rect(0, 0, 1, 1)
    with pytest.raises(AttributeError, match=r"\.set\('clip', value\)"):
        rect.clip = "auto"  # type: ignore[method-assign]
    assert rect.set("clip", "auto").get("clip") == "auto"


def test_a_users_own_subclass_may_still_override_its_methods() -> None:
    class Badge(vs.Group):
        def label(self) -> str:
            return "own"

    badge = Badge()
    badge.label = lambda: "patched"  # type: ignore[method-assign]
    assert badge.label() == "patched"


@pytest.mark.parametrize(("make", "message"), [
    (lambda: vs.circle(0, 0, -3), r"<circle> r must be >= 0, got -3"),
    (lambda: vs.ellipse(0, 0, 2, -1), r"<ellipse> ry must be >= 0, got -1"),
    (lambda: vs.Use(width=-3), r"<use> width must be >= 0, got -3"),
    (lambda: vs.Image(href="a.png", width=10, height=vs.mm(-2)), r"<image> height must be >= 0, got -2mm"),
    (lambda: vs.rect(0, 0, 1, 1).set("rx", -1), r"<rect> rx must be >= 0, got -1"),
], ids=["circle", "ellipse", "use", "image", "rect-rx"])
def test_a_negative_size_or_radius_is_refused(make, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        make()


def test_move_points_at_translate() -> None:
    with pytest.raises(AttributeError, match=r"no method 'move'; use translate\(\.\.\.\)"):
        vs.rect(0, 0, 1, 1).move(5, 5)  # type: ignore[attr-defined]


@pytest.mark.parametrize("value", ["blur(2px) drop-shadow(0 0 1px rgb(0 0 0))", "url(#a) sepia(1)", "var(--f)"])
def test_css_filter_values_are_written_as_given(value: str) -> None:
    assert vs.rect(0, 0, 1, 1, filter=value).get("filter") == value


def test_unknown_css_filter_function_suggests() -> None:
    with pytest.raises(ValueError, match=r"'blurr' is not a CSS filter function; did you mean 'blur'\?"):
        vs.rect(0, 0, 1, 1, filter="blurr(2px)")
