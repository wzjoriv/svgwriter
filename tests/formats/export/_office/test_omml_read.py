"""Office equations read back as LaTeX."""

import pytest
from lxml import etree

pytest.importorskip("latex2mathml")
from svgwriter.formats.export._office._omml import latex_to_omml  # noqa: E402
from svgwriter.formats.export._office._omml_read import omml_to_latex  # noqa: E402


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
