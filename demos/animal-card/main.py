"""# Animal card

A trading card for an animal, drawn from flat shapes. `@svg.widgets.controls` declares a control per
parameter, so `svgwriter preview` shows a form beside the card, a notebook can call `svg.explore(card)`,
and `svg.sweep` turns the same parameters into an animation.
"""

# %%
from animations import deal
from components import ANIMALS, MARGIN, card_face

import svgwriter as svg

ACCENTS = {"teal": "#0d9488", "sky": "#0284c7", "violet": "#7c3aed", "rose": "#e11d48", "amber": "#d97706"}
ASPECT = 1.4      # trading cards are 63 x 88 mm
WIDTH = 240

# %% [markdown]
# The card is a function of its controls. The animal drawings, the stat bars and the face come from
# `components/`; the accent colour tints the drawing panel, the habitat badge and the bars.

# %%
@svg.widgets.controls(
    animal=svg.widgets.Segmented(list(ANIMALS), value="Fox"),
    accent=svg.widgets.Swatches(ACCENTS, value="#0d9488"),
    radius=svg.widgets.Slider(0, 24, step=1, value=16, label="corner radius"),
)
def card(doc: svg.Document, *, animal: str = "Fox", accent: str = "#0d9488", radius: float = 16) -> svg.Document:
    """Draw the card into *doc* and size the page to it, with a clear margin around it."""
    height = WIDTH * ASPECT
    group = card_face(doc, animal, ANIMALS[animal], svg.Color.parse(accent), width=WIDTH, height=height,
                      radius=radius)
    group.animate.apply(deal)
    return doc.fit(padding=MARGIN)


# %% [markdown]
# The sweep steps through the animals while the accent colour changes; the project builds it as a GIF and
# as an animated SVG next to the card.

# %%
sweep = svg.sweep(card, animal=list(ANIMALS), accent=list(ACCENTS.values())[:3], duration=3, fps=12,
                  name="sweep")
outputs = [card, sweep]

# %%
if __name__ == "__main__":
    print(*svg.Project.load().build(), sep="\n")
