"""# Math and diagrams

You will build: a card of famous formulas, a flowchart from a Mermaid file and a whiteboard sketch opened
from Excalidraw.

Run it from this folder with ``python math_and_diagrams.py``, or open ``math_and_diagrams.ipynb``.
"""

import svgwriter as svg

# %% [markdown]
# `svg.latex` turns a LaTeX formula into shapes you can colour, scale and place. For the best results
# install the math extra: `pip install "pysvgwriter[math]"`. A `VStack` (module 6) centres the formulas in a
# column on a card 420 units wide.

# %%
WIDTH = 420
FORMULAS = (
    (r"e^{i\pi} + 1 = 0", "#be123c"),
    (r"\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}", "#0f766e"),
    (r"\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}", "#1d4ed8"),
)

formulas = svg.Document()
formulas += svg.VStack(*(svg.latex(source, display=True).update(fill=color).scale(2.1) for source, color in FORMULAS),
                       gap=30, padding=(24, 40), align="center", width=WIDTH, fill="#f8fafc", radius=14)
formulas

# %% [markdown]
# ## Files made elsewhere
#
# `Document.open` reads a Mermaid flowchart, such as `assets/pipeline.mmd`, with no extra tools.

# %%
flow = svg.Document.open("assets/pipeline.mmd")
flow

# %% [markdown]
# It also reads Excalidraw whiteboard sketches. Like the flowchart, it arrives as ordinary shapes you can
# restyle and save in any format.

# %%
sketch = svg.Document.open("assets/sketch.excalidraw")
sketch

# %% [markdown]
# Save all three. Next: [8.5 Charts and graphs](../05_charts/charts.py) mixes in matplotlib charts and graphs.

# %%
formulas.save("04_math.svg")
flow.save("04_flowchart.svg")
sketch.save("04_sketch.svg")
