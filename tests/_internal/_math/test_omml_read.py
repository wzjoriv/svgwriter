"""Office equations read back as LaTeX."""

import shutil
import subprocess

import pytest
from lxml import etree

pytest.importorskip("latex2mathml")
import svgwriter as svg  # noqa: E402
from svgwriter._internal._math._constants import LATEX_SYMBOLS  # noqa: E402
from svgwriter._internal._math._omml import latex_to_omml  # noqa: E402
from svgwriter._internal._math._omml_read import omml_to_latex  # noqa: E402

ASCIIMATH = ["a-b", "-x", "x+-y", "a*b", "a**b", "a***b", "a xx b", "a!=b", "a<=b", "a->b", "a|->b",
             "sum_(i=1)^n i", "int_0^1 f(x) dx", "root(3)(x)", "alpha+varepsilon", "a cdot b", "a -: b", "oo",
             "del x", "grad f", "x !in A", "A sube B", "AA x", "EE y", "a ~~ b", "a -= b", "a ~ b", "a prop b",
             "a ^^ b", "not p", "a <=> b", "a -< b", "a o+ b", "A uu B", "O/", "a mlt b", "<<a>>", "|__x__|",
             "hat x", "bar x", "vec x", "dot x", "ddot x", "ul x", "cdots", "square", "diamond", "triangle",
             "frown", "/_ a", "CC", "NN", "QQ", "RR", "ZZ", "aleph", "a harr b", "a _|_ b", "a |== b", "f@g"]


@pytest.mark.parametrize(("source", "expected"), [
    (r"\frac{a+b}{c^2}", r"\frac{a+b}{c^{2}}"),
    (r"\sqrt{x}+\sqrt[3]{y}", r"\sqrt{x}+\sqrt[3]{y}"),
    (r"\int_0^1 x^2\,dx", r"\int_{0}^{1} x^{2}dx"),
    (r"\lim_{x \to 0} \frac{\sin x}{x}", r"\lim_{x\to 0}\frac{\sin x}{x}"),
    (r"\hat{y} = \sigma\left(b\right)", r"\hat{y}=\sigma \left( b \right)"),
    (r"\vec{v} \cdot \overline{AB}", r"\vec{v}\cdot \overline{AB}"),
    (r"\begin{matrix} a & b \\ c & d \end{matrix}", r"\begin{matrix}a & b \\ c & d\end{matrix}"),
    (r"\overbrace{a+b}", r"\overbrace{a+b}"),
    (r"\text{if } x", "\\text{if\u00a0}x"),
    (r"\{a\} \% 2", r"\{a\}\%2"),
])
def test_equations_read_back_as_latex(source, expected):
    assert omml_to_latex(etree.fromstring(latex_to_omml(source))) == expected


def test_latex_read_back_converts_again():
    source = r"\hat{y} = \sigma\left(\sum_{i=1}^{n} w_i x_i + b\right)"
    once = omml_to_latex(etree.fromstring(latex_to_omml(source)))
    assert omml_to_latex(etree.fromstring(latex_to_omml(once))) == once


def test_equations_inside_a_paragraph_are_found():
    paragraph = etree.fromstring(f'<p xmlns:x="urn:x">{latex_to_omml("x")}{latex_to_omml("y")}</p>')
    assert omml_to_latex(paragraph) == "x y"


@pytest.mark.parametrize("source", ASCIIMATH)
def test_asciimath_reads_back_as_plain_latex(source):
    latex = svg.math.asciimath(source).to_latex()
    assert latex.isascii() and r"\minus" not in latex


@pytest.mark.parametrize(("source", "expected"), [
    ("a-b", "a-b"), ("a*b", r"a\cdot b"), ("EE y", r"\exists y"), ("x !in A", r"x\notin A"),
    ("RR", r"\mathbb{R}"), ("dot x", r"\dot{x}"), ("ddot x", r"\ddot{x}"), ("frown", r"\frown"),
])
def test_asciimath_operators_use_standard_commands(source, expected):
    assert svg.math.asciimath(source).to_latex() == expected


@pytest.mark.skipif(shutil.which("pdflatex") is None, reason="no TeX installed")
def test_latex_read_back_compiles(tmp_path):
    formulas = [svg.math.asciimath(source).to_latex() for source in ASCIIMATH]
    formulas += [command for command in set(LATEX_SYMBOLS.values()) if command.startswith("\\")]
    body = "\n".join(f"${formula}$\\par" for formula in formulas)
    (tmp_path / "check.tex").write_text("\\documentclass{article}\\usepackage{amsmath,amssymb}\\begin{document}\n"
                                       + body + "\n\\end{document}\n", encoding="utf-8")
    run = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "check.tex"], cwd=tmp_path,
                         capture_output=True, text=True, errors="replace", timeout=120, check=False)
    assert run.returncode == 0, run.stdout[-2000:]
