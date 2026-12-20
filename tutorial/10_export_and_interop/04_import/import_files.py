"""# Import

You will build: a café sign made in Inkscape, opened, edited by the names its author gave it and saved again,
with an icon pasted in from SVG text, then printed to PDF and read back.

Run it from this folder with ``python import_files.py``, or open ``import_files.ipynb``. The sample files are
in ``assets/``.
"""

import svgwriter as svg

# %% [markdown]
# `Document.open` reads a file made elsewhere. `assets/sign.svg` was laid out in Inkscape, in millimeters,
# with three layers. It opens as an ordinary document.

# %%
sign = svg.Document.open("assets/sign.svg")
print(list(sign.layers))
sign

# %% [markdown]
# Inkscape lets its user name objects (the names in its Objects panel). `sign["name"]` finds an element by
# its id or that name, so you can edit the parts the author named. Remove the draft notes layer, change the
# opening hours and recolor the board.

# %%
sign.layers["Notes"].remove()
sign["Hours"].text_content = "Open 7 – 18, every day"
sign["Board"].fill = "#fef3c7"
sign["Board"].stroke = "#b45309"
sign["Title"].fill = "#92400e"
sign["Hours"].fill = "#b45309"
sign

# %% [markdown]
# `Document.from_string` reads SVG text, such as an icon copied from a website. Adding a document to another
# puts in a copy as one group, so it can be scaled and placed like any shape.

# %%
CUP = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#92400e"
     stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M4 8h12v6a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z"/><path d="M16 10h2a3 3 0 0 1 0 6h-2"/>
  <path d="M8 2v3M12 2v3"/></svg>"""
cup = svg.Document.from_string(CUP)
icon = sign.add(cup).scale(0.6)
icon.align(sign["Board"], "top_left", offset=(6, 6))
sign

# %% [markdown]
# PDF files open the same way, as shapes and text you can edit again; `page=` picks a page. Save the sign as
# a PDF, as a printer would get it, and read it back beside the edited drawing.

# %%
sign.save("04_sign.pdf")
proof = svg.Document.open("04_sign.pdf", page=0)
print(len(proof.root.find_all("text")), "text elements came back")
svg.show(sign, proof)

# %% [markdown]
# Saving writes the sign back with its layers and names, so it still opens as an Inkscape drawing. PowerPoint
# decks open slide by slide with `Document.open_all`, as in [10.3 PowerPoint](../03_powerpoint/powerpoint.py).
# Next: [10.5 Batches](../05_batches/batches.py) draws thousands of shapes fast.

# %%
sign.save("04_sign.svg")
