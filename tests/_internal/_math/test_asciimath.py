import pytest

from svgwriter._internal._math._asciimath import asciimath_to_mathml

HEAD = '<math xmlns="http://www.w3.org/1998/Math/MathML">'

# Examples from the AsciiMath syntax page (asciimath.org), with the MathML structure they produce.
CASES = [
    ("x^2", "<msup><mi>x</mi><mn>2</mn></msup>"),
    ("x_1^2", "<msubsup><mi>x</mi><mn>1</mn><mn>2</mn></msubsup>"),
    ("a/b", "<mfrac><mi>a</mi><mi>b</mi></mfrac>"),
    ("(a+b)/c", "<mfrac><mrow><mi>a</mi><mo>+</mo><mi>b</mi></mrow><mi>c</mi></mfrac>"),
    ("sqrt x", "<msqrt><mi>x</mi></msqrt>"),
    ("root(3)(x)", "<mroot><mi>x</mi><mn>3</mn></mroot>"),
    ("frac(a)(b)", "<mfrac><mi>a</mi><mi>b</mi></mfrac>"),
    ("stackrel(def)(=)", "<mover><mo>=</mo><mrow><mi>d</mi><mi>e</mi><mi>f</mi></mrow></mover>"),
    ("hat x", '<mover accent="true"><mi>x</mi><mo>^</mo></mover>'),
    ("ul x", '<munder accentunder="true"><mi>x</mi><mo>_</mo></munder>'),
    ("bb A", '<mstyle mathvariant="bold"><mi>A</mi></mstyle>'),
    ("color(red)(x)", '<mstyle mathcolor="red"><mi>x</mi></mstyle>'),
    ("abs(x)", "<mrow><mo>|</mo><mi>x</mi><mo>|</mo></mrow>"),
    ('"text"', "<mtext>text</mtext>"),
    ("text(if)", "<mtext>if</mtext>"),
    ("alpha beta", "<mi>α</mi><mi>β</mi>"),
    ("x in RR", "<mi>x</mi><mo>∈</mo><mo>ℝ</mo>"),
    ("a -> b", "<mi>a</mi><mo>→</mo><mi>b</mi>"),
    ("(a,b]", "<mrow><mo>(</mo><mi>a</mi><mo>,</mo><mi>b</mi><mo>]</mo></mrow>"),
    ("{: x :}", "<mrow><mi>x</mi></mrow>"),
    ("sin x", "<mi>sin</mi><mi>x</mi>"),
    ("sum_(i=1)^n i", "<munderover><mo>∑</mo><mrow><mi>i</mi><mo>=</mo><mn>1</mn></mrow><mi>n</mi></munderover><mi>i</mi>"),
    ("lim_(x->oo)", "<munder><mo>lim</mo><mrow><mi>x</mi><mo>→</mo><mo>∞</mo></mrow></munder>"),
    ("int_0^1", "<msubsup><mo>∫</mo><mn>0</mn><mn>1</mn></msubsup>"),
    ("[[a,b],[c,d]]", "<mrow><mo>[</mo><mtable><mtr><mtd><mi>a</mi></mtd><mtd><mi>b</mi></mtd></mtr>"
                      "<mtr><mtd><mi>c</mi></mtd><mtd><mi>d</mi></mtd></mtr></mtable><mo>]</mo></mrow>"),
    ("3.14", "<mn>3.14</mn>"),
]


@pytest.mark.parametrize(("source", "body"), CASES)
def test_asciimath_spec_examples(source, body):
    assert asciimath_to_mathml(source) == f"{HEAD}{body}</math>"


def test_asciimath_ragged_rows_stay_brackets():
    assert "<mtable>" not in asciimath_to_mathml("[[a,b],[c]]")


def test_asciimath_display():
    assert asciimath_to_mathml("x", display=True).startswith('<math xmlns="http://www.w3.org/1998/Math/MathML" display="block">')


def test_angle_is_a_symbol_not_ang_le():
    assert asciimath_to_mathml("angle A") == f"{HEAD}<mo>∠</mo><mi>A</mi></math>"
