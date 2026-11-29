"""# Game title screen

A retro game title screen: the title's two words carry their own effects, "Press start" blinks with a soft
glow, and the menu buttons glow and respond to the pointer. Each effect styles a range of the text or a whole
shape, so the title stays real, selectable text, and every effect animates with SMIL: the SVG plays in a
browser and the GIF plays anywhere.
"""

# %%
from animations import twinkle  # noqa: F401  (registers element.animate.twinkle)
from components import menu, starfield

import svgwriter as svg

EFFECT_NAMES = list(svg.effects.__all__)
PROJECT_URL = "https://wzjoriv.github.io/svgwriter"   # the credit links back to the docs
INSET = 16              # panel edge to page edge
TOP = 110               # top of the title block
MENU = ("New game", "Continue", "Options")

# %% [markdown]
# `title[start:end].effect(name)` moves that range of the title onto a copy just above it, so each word gets
# its own effect while the line keeps its spacing. Dropdowns pick the effects, so `svgwriter preview` (or
# `svg.explore` in a notebook) can try them all. A `VStack` lays out the title, the tagline, the prompt and
# the menu, centred on the page.

# %%
def effect_choice(label: str, value: str) -> svg.widgets.Dropdown:
    """The dropdown that picks the effect of *label*, starting at *value*."""
    return svg.widgets.Dropdown(EFFECT_NAMES, value=value, label=label)


def heading(title: str, first: str, second: str) -> svg.Group:
    """The title line, its first word carrying *first* and the rest *second*."""
    line = svg.text(title, font_size=96, font_weight="bold", letter_spacing=4).as_role("text")
    block = svg.Group(line)          # the effect copies land beside the line, inside this group
    words = title.split(" ", 1)
    line[0:len(words[0])].effect(first)
    if len(words) > 1:
        line[len(words[0]) + 1:len(title)].effect(second)
    return block


@svg.widgets.controls(title=svg.widgets.Text("Star Drift"), first=effect_choice("first word", "fire"),
                      second=effect_choice("second word", "metal"), buttons=effect_choice("buttons", "neon"))
def title_screen(doc: svg.Document, *, title: str = "Star Drift", first: str = "fire", second: str = "metal",
                 buttons: str = "neon") -> svg.Document:
    """Draw the starry backdrop, the title with an effect on each word, the blinking prompt and the menu."""
    box = doc.root.get("viewBox")
    backdrop, stars = starfield(box.width, box.height, inset=INSET, caption="made with svgwriter",
                                link=PROJECT_URL)
    doc += backdrop
    stars.animate.stagger("twinkle", step=0.15)
    tagline = svg.text("A journey past the last lighthouse", font_size=20).as_role("caption")
    prompt = svg.text("PRESS START", font_size=22, letter_spacing=6, font_weight="bold").as_role("prompt")
    prompt.effect.glow(3)
    prompt.animate.twinkle(low=0.0, dur=1.2)
    block = svg.VStack(heading(title, first, second), tagline, prompt, menu(MENU, effect=buttons), gap=28,
                       align="center", measure="geometry")   # glows bleed into the gaps
    doc += block
    bounds = block.bbox
    block.matrix = svg.Matrix.translate(box.width / 2 - bounds.x - bounds.width / 2, TOP - bounds.y)
    doc.text("v1.0", x=INSET + 24, y=box.height - INSET - 16).as_role("caption")
    return doc


# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
