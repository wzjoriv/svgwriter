# Equations

To put a formula in a drawing, typeset it with `svg.math.latex` (also `svg.latex`), `svg.math.mathml` or
`svg.math.asciimath`. Each returns an equation group you place, scale and color like any other group:

```python
import svgwriter as svg

doc = svg.Document(320, 120)
basel = doc.add(svg.math.latex(r"\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}", display=True, font_size=20))
basel.align(doc, "top", offset=(0, 10))                            # centered near the top of the page
roots = doc.add(svg.math.asciimath("x = (-b +- sqrt(b^2 - 4ac))/(2a)", font_size=16).update(fill="#1d4ed8"))
roots.align(basel, "top", to="bottom", offset=(0, 14))             # under the first one
doc.save("formulas.svg")
doc
```

The equation is glyph outlines by default, so it needs no fonts and looks the same in every viewer and
every export. The sections below cover the three notations, sizing and placing an equation next to
text, the typesetting engines, real text instead of outlines, and what an equation keeps for
conversion, screen readers and Office files.

## Three ways in

- `svg.math.latex(source, display=False, engine="auto", preamble="", as_text=False)`: LaTeX math
  without delimiters, or any LaTeX body when it already holds `$` or a display environment.
  `preamble=` adds lines such as `\usepackage{...}` (real TeX only).
- `svg.math.mathml(source, display=False, as_text=False)`: a `<math>` element, with or without the
  MathML namespace. Its `alttext` becomes the equation's label.
- `svg.math.asciimath(source, display=False, as_text=False)`: AsciiMath (`sum_(i=1)^n i^3`,
  `[[a,b],[c,d]]`, `sqrt x`, `a/b`), read by svgwriter itself and typeset through MathML.

`display=True` sets the formula in display style: large operators with their limits above and below, and
full-size fractions, as in a paragraph of its own. MathML and AsciiMath are typeset by Ziamath
(`pip install "pysvgwriter[math]"`); without it they raise an `ImportError` naming that extra.

## Size, color and placement

`font_size=` sets an equation at a text size, as on text: `svg.math.latex(..., font_size=20)` matches text of `font_size=20`
(without it the size is 10). The start of its baseline is at `y = 0` of its own coordinates, its origin.
An equation has the theme role `text`, so unstyled formulas take the theme's text color, on a dark theme
too; color one with `fill=` on the equation, as `update(fill=...)` does above.

Like text, an equation has a baseline: `baseline_left`, `baseline_center`, `baseline_right` and the
`"baseline"` pivot. To set a formula inside a line of text, put it right of the text on the same baseline:

```python
line = svg.Document(320, 70)
label = line.text("The area is", x=20, y=42, font_size=20)
area = line.add(svg.math.latex(r"A = \pi r^2", font_size=20, engine="mathtext"))
area.right_of(label, gap=8, align="baseline")      # same baseline, 8 units after the text
line
```

Equations place like any element otherwise: `align`, `right_of`, `below` and the layouts (`svg.HStack`,
`svg.Grid`) use their outline box (see [Layout](layout.md)).

## Engines

LaTeX has three typesetters. `engine="auto"` takes the first available one that handles the formula:
real TeX (`latex` and `dvisvgm`, exact, every package through `preamble`), then Ziamath (pure Python,
the `math` extra), then matplotlib's mathtext. `svg.math.engines` lists the ones usable now:

```python
print(svg.math.engines)   # ('tex', 'ziamath', 'mathtext') with all three installed
```

Pick one with `engine="tex"`, `"ziamath"` or `"mathtext"`: TeX for the exact look of a paper and any
package, Ziamath for pure-Python installs and for `as_text`, mathtext when
only matplotlib is there. Environments decide which engines can take a formula. `"auto"` skips an engine
that cannot; when none can, the error names the environment and the engine or extra that would handle it.

| Environment | TeX | Ziamath | mathtext |
| --- | --- | --- | --- |
| `align`, `align*`, `gather`, `gather*`, `multline`, `multline*`, `equation`, `equation*` | yes | yes | no |
| `aligned`, `gathered`, `split` | yes | yes | no |
| `cases`, `matrix`, `pmatrix`, `bmatrix`, `Bmatrix`, `vmatrix`, `Vmatrix`, `smallmatrix`, `array` | yes | yes | no |
| `eqnarray`, `alignat`, `flalign`, `dcases` and any other package environment | yes | no | no |

TeX numbers `align`, `gather` and `multline` at the right edge of the text width, as a document would;
use the starred forms for a tight box. Ziamath numbers `align` next to the formula.

The errors you may meet:

- `svg.errors.DiagramToolError` when the chosen engine cannot take the formula (``\begin{eqnarray} is not
  supported by engine='ziamath'; it needs real TeX``), when `latex` or `dvisvgm` is missing for
  `engine="tex"`, or when TeX fails to compile the source (the message carries TeX's error);
- `ValueError` for an unknown engine name, or `as_text=True` with an engine other than Ziamath.

## Outlines or text

By default an equation is glyph outlines: it needs no fonts anywhere and looks the same in every
viewer. `as_text=True` writes real `<text>` instead, in the Ziamath math font: every glyph sits exactly
where the typesetter put it, stretched brackets, radicals and arrows are the font's own size variants
and assembly pieces, and the glyphs used are embedded as an `@font-face` subset (fontTools, part of
the `math` extra). The equation then renders the same as the outlines, in svgwriter's PNG and PDF
output and in browsers, and its characters can be selected, copied and searched. It needs Ziamath, so
it takes `engine="auto"` or `"ziamath"`.

```python
formula = svg.math.latex(r"\left(\frac{a}{b}\right)^2", display=True, as_text=True)
formula
```

## Sources, conversion and accessibility

Every equation is a `svg.math.Equation` (a `Group`) that keeps its source and font size
(`data-latex`, `data-mathml` or `data-asciimath`, and `data-math-size`) and opens again as an
`Equation` from SVG files. `eq.source` is the source and `eq.notation` its notation, and it converts
between notations:

```python
eq = svg.math.asciimath("a/sqrt(b)")
print(eq.notation, eq.source)   # asciimath a/sqrt(b)
print(eq.to_latex())            # \frac{a}{\sqrt{b}}
print(eq.to_mathml()[:60])      # <math xmlns="http://www.w3.org/1998/Math/MathML"><mfrac>...
eq
```

`to_omml()` gives Office Math. Each equation carries a `<title>`, `role="img"` and an `aria-label`
with its source (or the MathML `alttext`), so screen readers announce it as one formula.

PowerPoint and Word exports write equations from any of the three notations as native, editable Office
equations, with the label as the shape's alt text; see
[Equations in Office files](office.md#equations). Other formats keep the outlines (or the text, with
`as_text=True`); see the [export guide's format table](export.md#what-each-format-keeps).
