"""# Game title screen

The title screen of a made-up retro adventure, *Ember Keep*: a moonlit night in parallax layers, a castle on
its hill, pines and grass scrolling past, and a pixel knight with a banner standing guard beside the menu. The
title's two words wear their own effects and stay real, selectable text; every motion is SMIL, so the SVG
plays in a browser and the GIF plays anywhere.
"""

# %%
import animations  # noqa: F401  (registers the flip, scroll and twinkle presets)
from components import layers, sprites, ui

import svgwriter as svg

PROJECT_URL = "https://wzjoriv.github.io/svgwriter"   # the credit links back to the docs
INSET = 16              # panel edge to page edge
LOOP = 6.0              # seconds before the whole screen repeats
EFFECTS = ("fire", "metal", "ice", "neon", "glass", "smoke", "snow", "embossed_metal", "sticker", "glitch")
MENU = ("Start", "Continue", "Options")

# %% [markdown]
# The scene is a stack of layers, one module each in `components/layers/`, drawn far to near inside the
# rounded panel. The stars are one `svg.batch.circles`, twinkling through `batch.animate` with a stagger;
# the pines and the ground are tiled one period past the edge and `scroll` by whole periods, the nearer
# layer faster, so the loop never shows a seam.

# %%
def scene(width: float, height: float) -> svg.Group:
    """The parallax night: sky, stars and moon, mountains, the castle, pines and the ground, far to near."""
    panel = svg.Group(layers.sky(width, height), layers.stars(width, height * 0.62), layers.moon(),
                      layers.mountains(width), layers.castle())
    panel.add_all([layers.pines(width, loop=LOOP), layers.ground(width, height, loop=LOOP)])
    return panel.clip(svg.rect(0, 0, width, height, rx=18))


# %% [markdown]
# The front layer is laid out, not positioned by hand: a `VStack` holds the title, the menu window and the
# prompt, centerd on the panel with `place`; the knight keeps to the menu's left with `left_of(..., keep=True)`,
# and the version tag sits at the panel's bottom-left corner.

# %%
def effect_choice(label: str) -> svg.widgets.Dropdown:
    """The dropdown that picks the effect of *label*, from the effects that read well on large text."""
    return svg.widgets.Dropdown(list(EFFECTS), label=label)


@svg.widgets.controls(title=svg.widgets.TextInput(), first=effect_choice("first word"),
                      second=effect_choice("second word"), banner=svg.widgets.ColorPicker(label="banner"))
def title_screen(doc: svg.Document, *, title: str = "Ember Keep", first: str = "fire", second: str = "metal",
                 banner: str = "#c0392b") -> svg.Document:
    """Draw the scene, the title with an effect on each word, the menu with the knight, and the prompt."""
    width, height = doc.width - 2 * INSET, doc.height - 2 * INSET
    doc += svg.rect(0, 0, doc.width, doc.height).as_role("background")
    doc += scene(width, height).translate(INSET, INSET)
    window = ui.menu(MENU)
    block = svg.VStack(ui.title(title, first=first, second=second, tagline="One knight. One banner. One long night."),
                       window, ui.prompt(), gap=30, align="center", sizing="geometry")
    doc += block
    block.place(doc.width / 2, doc.height / 2, at="center")
    doc += sprites.knight(banner).left_of(window, gap=28, align="bottom", keep=True)
    frame = svg.rect(INSET, INSET, width, height)
    doc += svg.text("v0.9.3").as_role("caption").place(frame.bottom_left + (24, -18), at="bottom_left")
    credit = svg.text("made with svgwriter").as_role("caption").place(frame.bottom_right + (-24, -18), at="bottom_right")
    doc += svg.A(credit, href=PROJECT_URL, target="_top")
    return doc


# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
