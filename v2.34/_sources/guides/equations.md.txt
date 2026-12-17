# Equations

`svg.math` typesets formulas from LaTeX, MathML or AsciiMath into an equation group you can place,
scale and colour like any other group. The most common entry, `svg.math.latex`, is also `svg.latex`.

```python
import svgwriter as svg

doc = svg.Document(320, 120)
doc.add(svg.math.latex(r"\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}", display=True)).scale(2).place(160, 40)
doc.add(svg.math.asciimath("x = (-b +- sqrt(b^2 - 4ac))/(2a)").update(fill="#1d4ed8")).scale(1.6).place(160, 95)
doc.save("formulas.svg")
```

## Three ways in

- `svg.math.latex(source, display=False, engine="auto", preamble="", as_text=False)`: LaTeX math
  without delimiters, or any LaTeX body when it already holds `$` or a display environment.
- `svg.math.mathml(source, display=False, as_text=False)`: a `<math>` element, with or without the
  MathML namespace. Its `alttext` becomes the equation's label.
- `svg.math.asciimath(source, display=False, as_text=False)`: AsciiMath (`sum_(i=1)^n i^3`,
  `[[a,b],[c,d]]`, `sqrt x`, `a/b`), read by svgwriter itself and typeset through MathML.

MathML and AsciiMath are typeset by Ziamath (`pip install "pysvgwriter[math]"`).

## Engines

LaTeX has three typesetters. `engine="auto"` takes the first available one that handles the formula:
real TeX (`latex` and `dvisvgm`, exact, every package through `preamble`), then Ziamath (pure Python,
the `math` extra), then matplotlib's mathtext. `svg.math.engines` lists the ones usable now:

```python
svg.math.engines   # ('tex', 'ziamath', 'mathtext') with all three installed
```

Environments decide which engines can take a formula. `"auto"` skips an engine that cannot; when none
can, the error names the environment and the engine or extra that would handle it.

| Environment | TeX | Ziamath | mathtext |
| --- | --- | --- | --- |
| `align`, `align*`, `gather`, `gather*`, `multline`, `multline*`, `equation`, `equation*` | yes | yes | no |
| `aligned`, `gathered`, `split` | yes | yes | no |
| `cases`, `matrix`, `pmatrix`, `bmatrix`, `Bmatrix`, `vmatrix`, `Vmatrix`, `smallmatrix`, `array` | yes | yes | no |
| `eqnarray`, `alignat`, `flalign`, `dcases` and any other package environment | yes | no | no |

TeX numbers `align`, `gather` and `multline` at the right edge of the text width, as a document would;
use the starred forms for a tight box. Ziamath numbers `align` next to the formula.

## Outlines or text

By default an equation is glyph outlines: it needs no fonts anywhere and looks the same in every
viewer. `as_text=True` writes real `<text>` instead, in the Ziamath math font: every glyph sits exactly
where the typesetter put it, stretched brackets, radicals and arrows are the font's own size variants
and assembly pieces, and the glyphs used are embedded as an `@font-face` subset (fontTools, part of
the `math` extra). The equation then renders the same as the outlines, in svgwriter's PNG and PDF
output and in browsers, and its characters can be selected, copied and searched.

```python
formula = svg.math.latex(r"\left(\frac{a}{b}\right)^2", display=True, as_text=True)
```

## Sources, conversion and accessibility

Every equation is a `svg.math.Equation` (a `Group`) that keeps its source and font size
(`data-latex`, `data-mathml` or `data-asciimath`, and `data-math-size`) and opens again as an
`Equation` from SVG files. It converts between notations:

```python
eq = svg.math.asciimath("a/sqrt(b)")
eq.notation      # 'asciimath'
eq.to_latex()    # '\\frac{a}{\\sqrt{b}}'
eq.to_mathml()   # '<math xmlns="http://www.w3.org/1998/Math/MathML"><mfrac>...'
```

`to_omml()` gives Office Math. Each equation carries a `<title>`, `role="img"` and an `aria-label`
with its source (or the MathML `alttext`), so screen readers announce it as one formula.

PowerPoint and Word exports write equations from any of the three notations as native, editable Office
equations, with the label as the shape's alt text; see
[Diagrams and Office files](diagrams-and-office.md#office-files).
