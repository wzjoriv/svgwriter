"""# Live preview

You will build: a badge you watch change as you work on it, shown step by step, side by side and at a moment
of its animation, then tuned with sliders.

Run it from this folder with ``python live_preview.py``: the pictures open in one browser tab that updates
as the script runs. Or open ``live_preview.ipynb``, where they appear under each cell.
"""

import svgwriter as svg

# %% [markdown]
# `show()` shows a picture now, wherever the code runs. In a notebook it lands under the cell, even from the
# middle of a loop. In a script the first call opens a browser tab and later calls update that same tab, so
# you can keep the tab beside your editor and run the script again after each change. Here the badge grows
# one step per loop.

# %%
FONT = "Arial, Helvetica, sans-serif"


def badge(size: float, color: str = "#2563eb") -> svg.Group:
    """A round badge *size* units across with a star in the middle."""
    ring = svg.group()
    ring.circle(0, 0, size / 2, fill="white", stroke=color, stroke_width=size / 12)
    ring.add(svg.paths.star(0, 0, size / 4, size / 9, fill=color))
    return ring


for size in (40, 70, 100):
    frame = svg.Document(120, 120)
    frame.add(badge(size)).place(60, 60)
    frame.show()

# %% [markdown]
# `svg.show(a, b, c)` puts several pictures side by side in one view, handy for comparing versions.

# %%
svg.show(badge(80, "#2563eb"), badge(80, "#16a34a"), badge(80, "#dc2626"))

# %% [markdown]
# An animation can be shown at one moment: `seconds=` picks the time. The badge spins once a second, so at
# 0.125 seconds it has turned an eighth of the way.

# %%
doc = svg.Document(120, 120)
spinner = doc.add(badge(100)).place(60, 60)
spinner.animate.spin(duration=1, repeat="indefinite")
doc.show(seconds=0.125)

# %% [markdown]
# `explore` adds controls to one shape: sliders for its numbers and a colour picker for its paint. Every
# change is applied to the shape, and `.code()` gives the call that makes it as it is now. In a notebook the
# controls sit beside the picture (`pip install "pysvgwriter[widget]"`); in a script they open in the browser
# tab. Here the sliders are moved from code.

# %%
dot = svg.circle(60, 60, 30, fill="#f59e0b")
view = dot.explore(r=(5, 55))
view.update(r=45, fill="#0ea5e9")
view.code()

# %% [markdown]
# The shape itself changed. Next: [8.2 Events](../02_events/events.py) makes shapes answer clicks and
# hovers.

# %%
doc.save("01_spinner.svg")
dot
