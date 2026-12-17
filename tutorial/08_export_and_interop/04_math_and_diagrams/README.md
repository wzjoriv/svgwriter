# Math and diagrams

You will build: a card of famous formulas, a flowchart from a Mermaid file and a whiteboard sketch opened
from Excalidraw.

Run it from this folder with ``python math_and_diagrams.py``, or open ``math_and_diagrams.ipynb``.

```python
import svgwriter as svg
```

`svg.latex` turns a LaTeX formula into shapes you can colour, scale and place. For the best results
install the math extra: `pip install "pysvgwriter[math]"`.

```python
WIDTH, HEIGHT = 420, 260
FORMULAS = (
    (r"e^{i\pi} + 1 = 0", "#be123c"),
    (r"\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}", "#0f766e"),
    (r"\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}", "#1d4ed8"),
)

formulas = svg.Document(WIDTH, HEIGHT)
formulas.rect(0, 0, WIDTH, HEIGHT, rx=14, fill="#fffbeb")
for index, (source, color) in enumerate(FORMULAS):
    formula = svg.latex(source, display=True).update(fill=color)
    formulas.add(formula.scale(2.1).place(WIDTH / 2, 52 + index * 76))
formulas
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="420"></p>

## Files made elsewhere

`Document.open` reads a Mermaid flowchart, such as `assets/pipeline.mmd`, with no extra tools.

```python
flow = svg.Document.open("assets/pipeline.mmd")
flow
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="480"></p>

It also reads Excalidraw whiteboard sketches. Like the flowchart, it arrives as ordinary shapes you can
restyle and save in any format.

```python
sketch = svg.Document.open("assets/sketch.excalidraw")
sketch
```

<p align="center"><img src="outputs/07-1.png" alt="Output of cell 7" width="340"></p>

Save all three. Next: [8.5 Charts and graphs](../05_charts/) mixes in matplotlib charts and graphs.

```python
formulas.save("04_math.svg")
flow.save("04_flowchart.svg")
sketch.save("04_sketch.svg")
```

```text
WindowsPath('04_sketch.svg')
```
