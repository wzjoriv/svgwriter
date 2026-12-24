"""# Game title screen

The title screen of a made-up retro adventure, *Ember Keep*: a moonlit night in parallax layers, a castle on
its hill, pines and grass scrolling past, and a pixel knight with a banner standing guard beside the menu. The
title's two words wear their own effects and stay real, selectable text; every motion is SMIL, so the SVG
plays in a browser and the GIF plays anywhere.
"""

# %%
import animations  # noqa: F401  (registers the flip, scroll and twinkle presets)
from components import layers, sprites, ui
from components.pixels import snap

import svgwriter as svg

PROJECT_URL = "https://wzjoriv.github.io/svgwriter"   # the credit links back to the docs
INSET = 16              # panel edge to page edge
LOOP = 6.0              # seconds before the whole screen repeats
GRASS = 0.866           # where the grass line runs, as a share of the panel height
MOON = (0.92, 0.16)     # the moon's center, as shares of the panel width and height
EFFECTS = ("fire", "metal", "ice", "neon", "glass", "smoke", "snow", "embossed_metal", "sticker", "glitch")
MENU = ("Start", "Continue", "Options")

# %% [markdown]
# The scene is a stack of layers, one module each in `components/layers/`, drawn far to near inside the
# rounded panel. Every layer stands on the grass line, a share of the panel height: the mountains and the
# castle's hill sink just below it behind the pines. The castle is a keep with walls and towers set `left_of` and
# `right_of` it, and the moon is a disc, its rim (the disc minus itself moved up and left) and craters (circles
# placed along its outline, cut by the disc), turned into pixels by testing each pixel's center with `contains`.
# The stars are one `svg.batch.circles`, twinkling through `batch.animate` with a stagger; the pines and the
# ground are tiled one period past the edge and `scroll` by whole periods, the nearer layer faster, so the loop
# never shows a seam.

# %%
def scene(width: float, height: float, grass: float) -> svg.Group:
    """The parallax night down to the *grass* line: sky, stars and moon, mountains, the castle, pines and the ground."""
    hidden = grass + 10
    panel = svg.Group(layers.sky(width, height), layers.stars(width, height * 0.62),
                      layers.moon(svg.Point(round(width * MOON[0]), round(height * MOON[1]))),
                      layers.mountains(width, base=hidden), layers.castle(width, base=hidden))
    panel.add_all([layers.pines(width, base=grass + 8, loop=LOOP), layers.ground(width, height, top=grass, loop=LOOP)])
    return panel.clip(svg.rect(0, 0, width, height, rx=18))


# %% [markdown]
# The front layer is laid out, not positioned by hand: a `VStack` holds the title, the menu window and the
# prompt, centered on the panel with `place`; the knight keeps to the menu's left with `left_of(..., keep=True)`
# and stands on the grass, and the version tag sits at the panel's bottom-left corner.

# %%
def effect_choice(label: str) -> svg.widgets.Dropdown:
    """The dropdown that picks the effect of *label*, from the effects that read well on large text."""
    return svg.widgets.Dropdown(list(EFFECTS), label=label)


@svg.widgets.controls(title=svg.widgets.TextInput(), first=effect_choice("first word"),
                      second=effect_choice("second word"), banner=svg.widgets.ColorPicker(label="banner"))
def title_screen(doc: svg.Document, *, title: str = "Ember Keep", first: str = "fire", second: str = "metal",
                 banner: str = "#c0392b") -> svg.Document:
    """Draw the scene, the title with an effect on each word, the menu with the knight, and the prompt."""
    width, height = doc.view_box.width - 2 * INSET, doc.view_box.height - 2 * INSET
    doc += svg.rect(0, 0, doc.view_box.width, doc.view_box.height).as_role("background")
    grass = snap(height * GRASS, 4)
    doc += scene(width, height, grass).translate(INSET, INSET)
    window = ui.menu(MENU)
    block = svg.VStack(ui.title(title, first=first, second=second, tagline="One knight. One banner. One long night."),
                       window, ui.prompt(), gap=30, align="center", sizing="geometry")
    doc += block
    block.place(doc.view_box.width / 2, doc.view_box.height / 2, at="center")
    frame = svg.rect(INSET, INSET, width, height)
    knight = doc.add(sprites.knight(banner)).left_of(window, gap=28, keep=True)
    knight.place(knight.bbox.center.x, frame.y + grass + 4, at="bottom_center")
    doc += svg.text("v0.9.3").as_role("caption").place(frame.bottom_left + (24, -18), at="bottom_left")
    credit = svg.text("made with svgwriter").as_role("caption").place(frame.bottom_right + (-24, -18), at="bottom_right")
    doc += svg.A(credit, href=PROJECT_URL, target="_top")
    return doc


# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
