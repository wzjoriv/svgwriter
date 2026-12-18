# Math

You will build: a card of famous formulas typeset from LaTeX, the same kind of formula written in AsciiMath
and MathML, and a formula sheet whose equations stay selectable text.

Run it from this folder with ``python math_text.py``, or open ``math_text.ipynb``. For the best results install
the math extra: ``pip install "pysvgwriter[math]"``.

```python
import svgwriter as svg
```

`svg.math.latex` typesets a LaTeX formula into a group of shapes you can color, scale and place like any
other. `display=True` uses the larger display style, as for a formula on its own line. `svg.math.engines`
lists the typesetters found on this computer; the first one is used.

```python
print(svg.math.engines)
euler = svg.math.latex(r"e^{i\pi} + 1 = 0", display=True)
euler.scale(2)
```

```text
('tex', 'ziamath', 'mathtext')
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="200"></p>

Three formulas on a card: a `VStack` (module 6) centers them in a column, each in its own color.

```python
WIDTH = 420
FORMULAS = (
    (r"e^{i\pi} + 1 = 0", "#be123c"),
    (r"\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}", "#0f766e"),
    (r"\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}", "#1d4ed8"),
)

formulas = svg.Document()
formulas += svg.VStack(*(svg.math.latex(source, display=True).update(fill=color).scale(2.1)
                         for source, color in FORMULAS),
                       gap=30, padding=(24, 40), align="center", width=WIDTH, fill="#f8fafc", corner_radius=14)
formulas
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="420"></p>

## Other ways to write math

AsciiMath is quick to type: `sqrt`, `/` for fractions, `+-` for plus or minus. MathML is the XML that web
pages and many tools exchange. Both give the same kind of equation.

```python
quadratic = svg.math.asciimath("x = (-b +- sqrt(b^2 - 4ac))/(2a)", display=True)
energy = svg.math.mathml("<math><mi>E</mi><mo>=</mo><mi>m</mi><msup><mi>c</mi><mn>2</mn></msup></math>")
svg.HStack(quadratic.scale(1.6), energy.scale(1.6), gap=40, align="center")
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="253"></p>

Each equation remembers what it was written in and converts to the other notations, so a formula typed in
AsciiMath can go into a LaTeX paper or a web page.

```python
print(quadratic.notation, energy.notation)
print(energy.to_latex())
print(svg.math.asciimath("a/sqrt(b)").to_latex())
```

```text
asciimath mathml
E=mc^{2}
\frac{a}{\sqrt{b}}
```

## Formulas as text

By default a formula is drawn as outlines, so it looks the same everywhere with no fonts installed.
`as_text=True` writes real text in a math font instead, with just the letters it uses embedded in the file:
a reader can then select, copy and search the formula.

```python
FONT = "Georgia, serif"
RULES = (
    ("Pythagoras", r"a^2 + b^2 = c^2"),
    ("Circle", r"A = \pi r^2"),
    ("Mean", r"\bar{x} = \frac{1}{n}\sum_{i=1}^{n} x_i"),
)
cells = []
for name, source in RULES:
    cells += [svg.text(name, font_size=16, fill="#475569", font_family=FONT),
              svg.math.latex(source, display=True, as_text=True).scale(1.5)]
table = svg.Grid(*cells, columns=2, gap=(18, 24), align="center", justify="start")
sheet = svg.Document()
sheet += svg.VStack(svg.text("Formula sheet", font_size=22, font_weight="bold", fill="#0f172a", font_family=FONT),
                    table, gap=18, padding=24, align="start", fill="white", corner_radius=12, stroke="#cbd5e1")
sheet
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="227"></p>

Save both. Next: [5.6 Project: book cover](../06_project_book_cover/) puts this module together in
a book cover.

```python
formulas.save("05_formulas.svg")
sheet.save("05_formula_sheet.svg")
```
