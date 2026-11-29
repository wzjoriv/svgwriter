"""# Playing card

An adjustable playing card. `@svg.widgets.controls` declares a control per parameter, so
`svgwriter preview` shows a form beside the card, a notebook can call `svg.explore(card)`, and
`svg.sweep` turns the same parameters into an animation.
"""

# %%
from animations import deal
from components import MARGIN, PIP_COLUMNS, face

import svgwriter as svg

RANKS = ["A", *PIP_COLUMNS, "J", "Q", "K"]
SUITS = {"♠": "foreground", "♥": "error", "♦": "error", "♣": "foreground"}
"""Each suit's ink, as a palette colour of the theme."""
ASPECT = 1.4      # poker cards are 63 x 88 mm

# %% [markdown]
# The card is a function of its controls. The corner indices, the pips and the court panel are layout
# groups from `components/`: they size themselves to their content and to the card, so changing the
# width re-lays out every part.

# %%
@svg.widgets.controls(
    rank=svg.widgets.Segmented(RANKS, value="Q"),
    suit=svg.widgets.Segmented(list(SUITS), value="♥"),
    hue=svg.widgets.Slider(0, 360, step=1, value=330, format="{:.0f}°"),
    iridescence=svg.widgets.Slider(0, 1, step=0.05, value=0.35),
    glow=svg.widgets.Toggle(True, label="glow"),
    radius=svg.widgets.Slider(0, 30, step=1, value=14, label="corner radius"),
    width=svg.widgets.Slider(160, 320, step=10, value=220, label="card width"),
)
def card(doc: svg.Document, *, rank: str = "Q", suit: str = "♥", hue: float = 330,
         iridescence: float = 0.35, glow: bool = True, radius: float = 14, width: float = 220) -> svg.Document:
    """Draw the card on felt into *doc* and size the page to it."""
    height = width * ASPECT
    theme = doc.theme
    ink = theme.palette[SUITS[suit]]
    accent = svg.Color.from_hsl(hue, 0.65, 0.45)
    doc.rect(0, 0, width + 2 * MARGIN, height + 2 * MARGIN).as_role("felt")

    group = face(doc, rank, suit, ink, accent, hue=hue, iridescence=iridescence, glow=glow, radius=radius,
                 width=width, height=height)
    group.animate.apply(deal)
    return doc.fit()


# %% [markdown]
# The sweep steps through every suit while the hue turns a full circle and the iridescence swells; the
# project builds it as a GIF and as an animated SVG next to the card.

# %%
sweep = svg.sweep(card, suit=list(SUITS), hue=(0, 360), iridescence=(0.1, 0.8), duration=4, fps=12,
                  ease="ease-in-out", name="sweep")
outputs = [card, sweep]

# %%
if __name__ == "__main__":
    print(*svg.Project.load().build(), sep="\n")
