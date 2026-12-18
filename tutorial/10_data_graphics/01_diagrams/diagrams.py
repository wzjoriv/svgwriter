"""# Diagrams and graphs

You will build: a flowchart opened from a Mermaid file, a whiteboard sketch opened from Excalidraw, and a
small network drawn from a networkx graph.

Run it from this folder with ``python diagrams.py``, or open ``diagrams.ipynb``. The network cell is skipped
when networkx is not installed.
"""

import importlib.util

import svgwriter as svg

# %% [markdown]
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
# A networkx graph is drawn as circles, lines and labels; a node's `fill` attribute colours it. For formulas,
# see [5.5 Math](../../05_text/05_math/math_text.py).

# %%
graph_doc = svg.Document(260, 190)
if importlib.util.find_spec("networkx") is not None:
    import networkx as nx

    graph = nx.Graph([("a", "b"), ("b", "c"), ("c", "a"), ("c", "d"), ("d", "e")])
    graph.nodes["c"]["fill"] = "#f59e0b"
    drawn = graph_doc.add(graph)
    drawn.scale(min(220 / drawn.bbox.width, 150 / drawn.bbox.height)).place(130, 95)
graph_doc

# %% [markdown]
# Save all three. Next: [10.2 Charts](../02_charts/charts.py) draws charts from numbers.

# %%
flow.save("01_flowchart.svg")
sketch.save("01_sketch.svg")
graph_doc.save("01_graph.svg")
