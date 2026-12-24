import io
import zipfile

import numpy as np
import pytest

import svgwriter as svg

pytest.importorskip("ziamath")
pytest.importorskip("fontTools")

PIXEL_TOLERANCE = 1.0
"""Largest mean absolute gray difference (0-255) between text and outline renders of one equation."""

SOURCES = [
    r"\frac{a}{b} + x^2",
    r"\left(\frac{a}{b}\right)^2 + \sqrt{x^2+1}",
    r"\sum_{n=0}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}",
    r"\left\{\begin{matrix}1\\2\\3\\4\\5\end{matrix}\right.",
    r"\int_0^1 \overrightarrow{AB}\,dx",
]
MATHML = ('<math xmlns="http://www.w3.org/1998/Math/MathML"><mfrac><mi>a</mi><msqrt><mi>b</mi></msqrt></mfrac>'
          "<mo>=</mo><msup><mi>x</mi><mn>2</mn></msup></math>")


def _gray(group: svg.Group) -> np.ndarray:
    doc = svg.Document(160, 90)
    doc.rect(0, 0, 160, 90, fill="white")
    doc.add(group).place(80, 45)
    return doc.to_object("numpy", scale=3)[..., :3].mean(axis=2) * 255


def test_math_namespace_shares_latex_with_the_top_level():
    assert svg.math.latex is svg.latex
    assert "mathml" in dir(svg.math) and not hasattr(svg, "mathml")
    assert set(svg.math.engines) <= {"tex", "ziamath", "mathtext"} and "ziamath" in svg.math.engines


@pytest.mark.parametrize("engine", ["ziamath", "mathtext"])
def test_equations_carry_a_title_and_aria_label(engine):
    group = svg.math.latex(r"\frac{a}{b}", engine=engine)
    assert group[0].tag == "title" and group[0].text_content == r"\frac{a}{b}"
    assert group.get("aria-label") == r"\frac{a}{b}" and group.get("role") == "img"


@pytest.mark.parametrize("source", SOURCES)
def test_as_text_renders_like_the_outlines(source):
    outlines = svg.math.latex(source, engine="ziamath", display=True)
    text = svg.math.latex(source, engine="ziamath", display=True, as_text=True)
    assert text.find(svg.Text) is not None and text.find(svg.StyleTag) is not None
    assert np.abs(_gray(outlines) - _gray(text)).mean() < PIXEL_TOLERANCE


def test_as_text_is_searchable_text_with_its_characters():
    group = svg.math.latex(r"\left(\frac{a}{b}\right)^2", engine="ziamath", display=True, as_text=True)
    text = group.find(svg.Text).text_content
    assert "(" in text and ")" in text and "\U0001d44e" in text and "2" in text


def test_size_variants_take_another_font_subset():
    group = svg.math.latex(r"( \left(\frac{a}{b}\right)", engine="ziamath", display=True, as_text=True)
    families = {span.get("font-family") for span in group.find(svg.Text).children if span.text_content == "("}
    assert len(families) == 2
    assert group.find(svg.StyleTag).css.count("@font-face") == 2


def test_as_text_subsets_are_reproducible():
    first = svg.math.latex("x+y", engine="ziamath", as_text=True).find(svg.StyleTag).css
    assert svg.math.latex("x+y", engine="ziamath", as_text=True).find(svg.StyleTag).css == first


@pytest.mark.parametrize("engine", ["tex", "mathtext"])
def test_as_text_needs_ziamath(engine):
    with pytest.raises(ValueError, match="as_text"):
        svg.math.latex("x", engine=engine, as_text=True)


@pytest.mark.parametrize("as_text", [False, True])
def test_mathml_typesets_and_keeps_its_source(as_text):
    group = svg.math.mathml(MATHML, display=True, as_text=as_text)
    assert group.get("data-mathml") == MATHML and float(group.get("data-math-size")) == pytest.approx(10)
    assert group.get("aria-label") == "a b = x 2"
    assert group.bbox.width > 10


def test_mathml_alttext_labels_the_equation():
    group = svg.math.mathml('<math alttext="a over b"><mfrac><mi>a</mi><mi>b</mi></mfrac></math>')
    assert group.get("aria-label") == "a over b"


def test_mathml_renders_like_its_latex():
    latex = svg.math.latex(r"\frac{a}{\sqrt{b}} = x^2", engine="ziamath", display=True)
    assert np.abs(_gray(svg.math.mathml(MATHML, display=True)) - _gray(latex)).mean() < PIXEL_TOLERANCE


@pytest.mark.parametrize("source", ["<mrow><mi>x</mi></mrow>", "<math><mi>x</math>"])
def test_mathml_rejects_other_input(source):
    with pytest.raises(ValueError):
        svg.math.mathml(source)


@pytest.mark.parametrize("fmt", ["pptx", "docx"])
@pytest.mark.parametrize("make", [lambda: svg.math.mathml(MATHML, as_text=True),
                                  lambda: svg.math.latex(r"\frac{a}{b}", engine="ziamath")])
def test_office_exports_write_editable_equations_with_alt_text(fmt, make):
    pytest.importorskip("pptx")
    pytest.importorskip("docx")
    pytest.importorskip("latex2mathml")
    doc = svg.Document(120, 60)
    doc.rect(0, 0, 20, 10)  # Word writes a lone equation as a paragraph, which has no alt text
    group = doc.add(make()).place(60, 30)
    archive = zipfile.ZipFile(io.BytesIO(doc.export(fmt)))
    xml = "".join(archive.read(name).decode("utf-8") for name in archive.namelist() if name.endswith(".xml"))
    assert "<m:f>" in xml and f'descr="{group.get("aria-label")}"' in xml.replace("\\\\", "\\")


@pytest.mark.parametrize("as_text", [False, True])
def test_asciimath_typesets_like_its_latex(as_text):
    group = svg.math.asciimath("sum_(i=1)^n i^3=((n(n+1))/2)^2", display=True, as_text=as_text)
    assert group.get("data-asciimath") == "sum_(i=1)^n i^3=((n(n+1))/2)^2" and group.bbox.width > 30
    latex = svg.math.latex(r"\sum_{i=1}^n i^3=\left(\frac{n(n+1)}{2}\right)^2", engine="ziamath", display=True)
    assert group.bbox.width == pytest.approx(latex.bbox.width, rel=0.15)


def test_asciimath_exports_as_an_office_equation():
    pytest.importorskip("pptx")
    doc = svg.Document(120, 60)
    doc.add(svg.math.asciimath("a/b")).place(60, 30)
    archive = zipfile.ZipFile(io.BytesIO(doc.export("pptx")))
    xml = "".join(archive.read(name).decode("utf-8") for name in archive.namelist() if name.endswith(".xml"))
    assert "<m:f>" in xml and 'descr="a/b"' in xml


ROUND_TRIPS = [
    ("latex", r"\frac{a}{\sqrt{b}}+x^{2}"),
    ("mathml", "<math><mfrac><mi>a</mi><msqrt><mi>b</mi></msqrt></mfrac><mo>+</mo><msup><mi>x</mi><mn>2</mn></msup></math>"),
    ("asciimath", "a/sqrt(b)+x^2"),
]


def _make(notation, source):
    return {"latex": lambda: svg.math.latex(source, engine="ziamath"), "mathml": lambda: svg.math.mathml(source),
            "asciimath": lambda: svg.math.asciimath(source)}[notation]()


@pytest.mark.parametrize(("notation", "source"), ROUND_TRIPS)
def test_equations_convert_between_notations(notation, source):
    pytest.importorskip("latex2mathml")
    equation = _make(notation, source)
    assert isinstance(equation, svg.math.Equation) and equation.notation == notation and equation.source == source
    assert equation.to_latex() == r"\frac{a}{\sqrt{b}}+x^{2}"
    assert "<m:f>" in equation.to_omml() and "<m:rad>" in equation.to_omml()
    again = svg.math.mathml(equation.to_mathml())
    assert again.to_latex() == equation.to_latex()
    assert svg.math.latex(equation.to_latex(), engine="ziamath").to_latex() == equation.to_latex()


@pytest.mark.parametrize(("notation", "source"), ROUND_TRIPS)
def test_equations_reopen_as_equations(notation, source):
    doc = svg.Document(40, 20)
    doc.add(_make(notation, source))
    back = svg.io.parse(doc.to_string()).find(svg.math.Equation)
    assert back is not None and back.notation == notation and back.source == source


def test_a_group_without_source_has_no_notation():
    with pytest.raises(ValueError, match="no source"):
        _ = svg.math.Equation().notation


ENVIRONMENTS = {
    "align": r"\begin{align} a &= b + c \\ d &= e \end{align}",
    "align*": r"\begin{align*} a &= b + c \\ d &= e \end{align*}",
    "gather": r"\begin{gather} a = b \\ c = d \end{gather}",
    "cases": r"f(x) = \begin{cases} 1 & x > 0 \\ 0 & \text{otherwise} \end{cases}",
    "matrix": r"\begin{matrix} a & b \\ c & d \end{matrix}",
    "pmatrix": r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}",
    "bmatrix": r"\begin{bmatrix} a & b \\ c & d \end{bmatrix}",
    "vmatrix": r"\begin{vmatrix} a & b \\ c & d \end{vmatrix}",
    "split": r"\begin{split} a &= b + c \\ &= d \end{split}",
    "multline": r"\begin{multline} a + b + c \\ + d + e \end{multline}",
}
TEX = pytest.mark.tool("latex", "dvisvgm")


@pytest.mark.parametrize("engine", [pytest.param("tex", marks=TEX), "ziamath"])
@pytest.mark.parametrize("name", ENVIRONMENTS)
def test_environments_typeset_on_tex_and_ziamath(engine, name):
    box = svg.math.latex(ENVIRONMENTS[name], engine=engine, display=True).bbox
    assert box.width > 5 and box.height > 10  # two rows at least


@pytest.mark.parametrize("name", ENVIRONMENTS)
def test_mathtext_names_the_environment_and_who_handles_it(name):
    with pytest.raises(svg.errors.DiagramToolError, match=r"begin\{.*mathtext.*Ziamath"):
        svg.math.latex(ENVIRONMENTS[name], engine="mathtext")


def test_auto_skips_engines_without_the_environment(monkeypatch):
    from svgwriter.library.math import _typeset

    monkeypatch.setattr(_typeset, "available_engines", lambda: ("ziamath", "mathtext"))
    assert svg.math.latex(ENVIRONMENTS["pmatrix"]).get("data-math-size") is not None
    monkeypatch.setattr(_typeset, "available_engines", lambda: ("mathtext",))
    with pytest.raises(svg.errors.DiagramToolError, match=r"pmatrix.*Ziamath \(pip install"):
        svg.math.latex(ENVIRONMENTS["pmatrix"])


def test_environments_only_tex_handles_say_so(monkeypatch):
    from svgwriter.library.math import _typeset

    monkeypatch.setattr(_typeset, "available_engines", lambda: ("ziamath", "mathtext"))
    with pytest.raises(svg.errors.DiagramToolError, match=r"eqnarray.*needs real TeX"):
        svg.math.latex(r"\begin{eqnarray} a &=& b \end{eqnarray}")


@pytest.mark.parametrize("engine", [pytest.param("tex", marks=TEX), "ziamath", "mathtext"])
def test_equations_take_the_color_set_on_them(engine):
    doc = svg.Document(60, 30)
    doc.rect(0, 0, 60, 30, fill="white")
    doc.add(svg.math.latex(r"\frac{1}{n^2}", engine=engine, display=True).update(fill="#ff0000")).place(30, 15)
    pixels = (doc.to_object("numpy", scale=3)[..., :3] * 255).astype(int)
    inked = pixels.sum(axis=2) < 600
    assert inked.any() and (pixels[inked][:, 0] > pixels[inked][:, 1] + 60).mean() > 0.8


@TEX
def test_tex_formulas_in_one_document_keep_their_own_glyphs():
    """dvisvgm names glyphs alike in every formula; a second formula must not draw the first one's glyphs."""
    def drawn(*sources):
        doc = svg.Document(200, 120)
        doc.rect(0, 0, 200, 120, fill="white")
        for index, source in enumerate(sources):
            doc.add(svg.math.latex(source, engine="tex", display=True)).scale(2).place(100, 30 + 60 * (index + 2 - len(sources)))
        return doc.to_object("numpy", scale=2)[120:, :, :3].mean(axis=2) * 255

    second = r"\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}"
    alone, after = drawn(second), drawn(r"\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}", second)
    assert np.abs(alone - after).mean() < PIXEL_TOLERANCE


@pytest.mark.parametrize("as_text", [False, True])
def test_ziamath_settings_made_elsewhere_do_not_change_equations(monkeypatch, as_text):
    """ziaplot sets Ziamath's identifiers to sans-serif on import; equations keep the default look."""
    from ziamath import config

    before = svg.math.latex("a+b", engine="ziamath", as_text=as_text).to_string()
    monkeypatch.setattr(config.math, "variant", "sans")
    monkeypatch.setattr(config, "svg2", False)
    assert svg.math.latex("a+b", engine="ziamath", as_text=as_text).to_string() == before
    assert config.math.variant == "sans" and not config.svg2


@pytest.mark.parametrize("as_text", [False, True])
@pytest.mark.parametrize("source", ["ldots", "a quad b", "dot x", "a quad b quad c"])
def test_composite_and_blank_glyphs_typeset(source, as_text):
    assert len(svg.math.asciimath(source, as_text=as_text)) >= 2


@pytest.mark.parametrize("make", [
    lambda: svg.math.latex(r"x^2 + 1", engine="ziamath"),
    lambda: svg.math.latex(r"x^2 + 1", engine="mathtext"),
    lambda: svg.math.latex(r"x^2 + 1", engine="ziamath", as_text=True),
    lambda: svg.math.asciimath("x^2 + 1"),
])
def test_unstyled_equations_take_the_theme_text_color(make):
    doc = svg.Document(60, 30, theme="dracula")
    doc.rect(0, 0, 60, 30).as_role("background")
    doc.add(make()).place(30, 15)
    assert "fill=\"black\"" not in doc.to_string()
    pixels = (doc.to_object("numpy", scale=3)[..., :3] * 255).astype(int)
    light = pixels.sum(axis=2) > 600
    assert light.any()


@pytest.mark.parametrize("engine", ["ziamath", "mathtext"])
def test_size_matches_a_text_size(engine):
    plain = svg.math.latex(r"\frac{a}{b} + x", engine=engine).local_bbox
    large = svg.math.latex(r"\frac{a}{b} + x", engine=engine, font_size=24)
    box = large.local_bbox
    assert plain is not None and box is not None
    assert box.height == pytest.approx(plain.height * 2.4, rel=1e-3)
    assert large.matrix.is_identity and float(str(large.get("data-math-size"))) == pytest.approx(24)
    assert large.baseline_left.y == pytest.approx(0) and box.y < 0
    with pytest.raises(ValueError, match="font_size"):
        svg.math.asciimath("x", font_size=0)


def test_equations_sit_on_a_text_baseline():
    label = svg.text("The area is", x=10, y=40, font_size=20)
    area = svg.math.latex(r"A = \pi r^2", font_size=20, engine="mathtext").right_of(label, gap=6, align="baseline")
    box = label.bbox
    assert box is not None and area.baseline_left == pytest.approx((box.x + box.width + 6, 40))
    area.baseline_left = label.baseline_right
    assert area.baseline_left == pytest.approx(label.baseline_right)
    assert area.classes == ["role-text"] and area.update(fill="red").style["fill"] == "red"
