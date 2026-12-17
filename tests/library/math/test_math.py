import io
import zipfile

import numpy as np
import pytest

import svgwriter as svg

pytest.importorskip("ziamath")
pytest.importorskip("fontTools")

PIXEL_TOLERANCE = 1.0
"""Largest mean absolute grey difference (0-255) between text and outline renders of one equation."""

SOURCES = [
    r"\frac{a}{b} + x^2",
    r"\left(\frac{a}{b}\right)^2 + \sqrt{x^2+1}",
    r"\sum_{n=0}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}",
    r"\left\{\begin{matrix}1\\2\\3\\4\\5\end{matrix}\right.",
    r"\int_0^1 \overrightarrow{AB}\,dx",
]
MATHML = ('<math xmlns="http://www.w3.org/1998/Math/MathML"><mfrac><mi>a</mi><msqrt><mi>b</mi></msqrt></mfrac>'
          "<mo>=</mo><msup><mi>x</mi><mn>2</mn></msup></math>")


def _grey(group: svg.Group) -> np.ndarray:
    doc = svg.Document(160, 90)
    doc.rect(0, 0, 160, 90, fill="white")
    doc.add(group).place(80, 45)
    return doc.to("numpy", scale=3)[..., :3].mean(axis=2)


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
    assert np.abs(_grey(outlines) - _grey(text)).mean() < PIXEL_TOLERANCE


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
    assert np.abs(_grey(svg.math.mathml(MATHML, display=True)) - _grey(latex)).mean() < PIXEL_TOLERANCE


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
    archive = zipfile.ZipFile(io.BytesIO(svg.export.export(doc, fmt)))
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
    archive = zipfile.ZipFile(io.BytesIO(svg.export.export(doc, "pptx")))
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
    back = svg.parse(doc.to_string()).find(svg.math.Equation)
    assert back is not None and back.notation == notation and back.source == source


def test_a_group_without_source_has_no_notation():
    with pytest.raises(ValueError, match="no source"):
        _ = svg.math.Equation().notation
