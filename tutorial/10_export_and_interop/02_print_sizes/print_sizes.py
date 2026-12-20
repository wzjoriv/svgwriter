"""# Print sizes and units

You will build: an A6 postcard measured in millimeters, ready to print at 300 dpi.

Run it from this folder with ``python print_sizes.py``, or open ``print_sizes.ipynb``.
"""

import svgwriter as svg

# %% [markdown]
# `size="a6-landscape"` makes a 148 x 105 mm page, and plain numbers on it count in millimeters.

# %%
card = svg.Document(size="a6-landscape")
page = svg.sizes.get("a6-landscape")
width, height = page.width, page.height
card.rect(0, 0, width, height, fill="#f8fafc")
print("viewBox:", card.root.get("viewBox"), "| width:", card.root.get("width"))
card

# %% [markdown]
# Lengths in other units convert to the page's millimeters when you pass them, like this 1-point border.
# To do sums with one, convert it first: `.to("mm").value` gives the quarter-inch margin as a plain number.

# %%
margin = svg.inch(0.25).to("mm").value
card.rect(margin, margin, width - 2 * margin, height - 2 * margin, fill="none", stroke="#a16207",
          stroke_width=svg.pt(1))
card

# %% [markdown]
# Font sizes work the same way: an 18-point title.

# %%
card.text("Greetings from 148 x 105 mm", x=width / 2, y=30, font_size=svg.pt(18),
          font_family="Georgia, serif", text_anchor="middle", fill="#713f12")
card

# %% [markdown]
# Angles take degrees (`svg.deg`) or turns (`svg.turn`): eight rays, each an eighth of a turn apart.

# %%
for index in range(8):
    ray = svg.rect(width / 2 - 0.6, 48, 1.2, 22, fill="#f59e0b")
    card += ray.rotate(svg.turn(index / 8), about=(width / 2, 70))
card.circle(width / 2, 70, 9, fill="#f59e0b")
card += svg.Polygon.regular(width - 22, height - 22, 6, 3, fill="#0ea5e9").rotate(svg.deg(30))
card

# %% [markdown]
# `dpi=300` saves the real size at print quality. Rarer units live in `svg.units` (such as `svg.units.km`).
# Next: [10.3 PowerPoint](../03_powerpoint/powerpoint.py) makes PowerPoint decks.

# %%
card.save("02_postcard.svg")
card.save("02_postcard.png", dpi=300)
print("02_postcard.png is", svg.Document.open("02_postcard.png").root.get("width"), "px wide")

