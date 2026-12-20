"""# Animal card

A trading card for an animal, drawn from flat shapes. `@svg.widgets.controls` declares a control per
parameter, so `svgwriter preview` shows a form beside the card, a notebook can call `svg.explore(card)`,
and `svg.sweep` turns the same parameters into an animation.
"""

# %%
import csv
from pathlib import Path

from animations import deal
from components import DRAWINGS, MARGIN, Animal, card_face

import svgwriter as svg

DATA = svg.Project.current().asset("data/animals.csv")
"""The card data; ``asset`` finds it from the project folder whatever the current folder is."""
STATS = ("speed", "size", "smarts")


def load_animals(path: Path = DATA) -> dict[str, Animal]:
    """Read the card data, one row per animal, and pair each row with its drawing from ``components/animals``."""
    with path.open(encoding="utf-8", newline="") as file:
        return {row["name"]: Animal(row["habitat"], {stat: int(row[stat]) for stat in STATS}, row["fact"],
                                    DRAWINGS[row["name"]])
                for row in csv.DictReader(file)}


ANIMALS = load_animals()

ACCENTS = {"teal": "#0d9488", "sky": "#0284c7", "violet": "#7c3aed", "rose": "#e11d48", "amber": "#d97706"}
ASPECT = 1.4
"""Trading cards are 63 x 88 mm."""
WIDTH = 240

# %% [markdown]
# The card is a function of its controls. The text of each card comes from `assets/data/animals.csv`; the
# drawings (one module per animal), the stat bars and the face come from `components/`. The face is one
# `VStack`, so nothing is placed by hand. The accent color tints the drawing panel, the habitat badge and
# the bars, and a rare card gets a holographic panel.

# %%
@svg.widgets.controls(
    animal=svg.widgets.Dropdown(list(ANIMALS)),
    accent=svg.widgets.SwatchPicker(ACCENTS),
    radius=svg.widgets.Slider(0, 24, step=1, label="corner radius"),
    rare=svg.widgets.Toggle(label="holographic"),
)
def card(doc: svg.Document, *, animal: str = "Fox", accent: str = "#0d9488", radius: float = 16,
         rare: bool = False) -> svg.Document:
    """Draw the card into *doc* and size the page to it, with a clear margin around it."""
    face = doc.add(card_face(animal, ANIMALS[animal], svg.Color.from_string(accent), width=WIDTH,
                             height=WIDTH * ASPECT, radius=radius, rare=rare))
    face.animate.pipe(deal)
    return doc.fit_to_content(padding=MARGIN)


# %% [markdown]
# The sweep steps through five of the animals while the accent color changes; the project builds it as a GIF and
# as an animated SVG next to the card.

# %%
sweep = svg.sweep(card, animal=["Fox", "Owl", "Panda", "Whale", "Bee"], accent=list(ACCENTS.values()), duration=5, fps=12,
                  name="sweep")
outputs = [card, sweep]

# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
