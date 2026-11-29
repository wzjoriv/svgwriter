"""# Keyboard kit

A mechanical keyboard from layout groups: each keycap is a `Grid` cell with its legends in a `VStack`, the
keys sit on a quarter-unit `Grid` read from a layout file in `assets/data/`, and the case stacks a badge
strip above the key well. Every control re-lays out or restyles the whole keyboard.
"""

# %%
from animations import press
from components import ALWAYS_ACCENT, HIGHLIGHTS, LAYOUTS, PROFILES, Style, badge, case, keyboard, keycap

import svgwriter as svg

BRAND = "svgwriter"
"""The name on the badge, and the word the keys type in the SVG."""
THEMES = {"light": None, "dark": "theme-dark.toml", "retro": "theme-retro.toml"}
"""Theme name to its file; ``light`` is the project theme, ``theme.toml``."""
ACCENTS = {"coral": "#f0603c", "teal": "#0f9b8e", "indigo": "#5b5bd6", "amber": "#e8a317", "graphite": "#4b4f58"}
FONTS = {"grotesk": "'Segoe UI', Helvetica, Arial, sans-serif",
         "mono": "'JetBrains Mono', Consolas, 'DejaVu Sans Mono', Menlo, monospace",
         "serif": "Georgia, 'Times New Roman', serif",
         "rounded": "'Arial Rounded MT Bold', 'Nunito', 'Varela Round', sans-serif"}
WEIGHTS = {"light": 300, "regular": 400, "medium": 500, "bold": 700}
TYPE_START = 1.0     # seconds before the first key press
TYPE_STEP = 0.3      # seconds between key presses
PAGE = 24            # margin around the keyboard

# %% [markdown]
# The controls: rows of buttons for the theme, layout, keycap profile and legends, sliders for the sizes,
# toggles for the shifted legends and the backlight, colour pickers for the accent and the glow, and text for
# the badge and the word the keys type.

# %%
@svg.widgets.controls(
    theme=svg.widgets.Segmented(list(THEMES), value="light"),
    layout=svg.widgets.Dropdown(list(LAYOUTS), value="65%"),
    iso=svg.widgets.Toggle(False, label="ISO (tall Enter, short Shift)"),
    profile=svg.widgets.Segmented(list(PROFILES), value="high", label="keycap profile"),
    accent=svg.widgets.Swatches(ACCENTS, value="#f0603c"),
    highlight=svg.widgets.Segmented(list(HIGHLIGHTS), value="none", label="accent keys"),
    brand=svg.widgets.Text(BRAND, label="badge"),
    typed=svg.widgets.Text(BRAND, label="typed word"),
    font=svg.widgets.Segmented(list(FONTS), value="grotesk", label="legend font"),
    weight=svg.widgets.Segmented(WEIGHTS, value=500, label="legend weight"),
    legend=svg.widgets.Slider(8, 24, step=1, value=15, label="legend size"),
    position=svg.widgets.Segmented(["top-left", "center"], value="top-left", label="legend position"),
    shifted=svg.widgets.Toggle(True, label="shifted legends"),
    unit=svg.widgets.Slider(36, 72, step=2, value=54, label="key size"),
    gap=svg.widgets.Slider(0, 6, step=0.5, value=1, label="key gap"),
    radius=svg.widgets.Slider(0, 16, step=1, value=6, label="keycap radius"),
    padding=svg.widgets.Slider(8, 48, step=1, value=22, label="case padding"),
    case_radius=svg.widgets.Slider(0, 40, step=1, value=18, label="case radius"),
    backlight=svg.widgets.Toggle(False),
    glow=svg.widgets.ColorPicker("#7df9ff", label="backlight colour"),
)
def keyboard_kit(doc: svg.Document, *, theme: str = "light", layout: str = "65%", iso: bool = False,
                 profile: str = "high",
                 accent: str = "#f0603c", highlight: str = "none", brand: str = BRAND, typed: str = BRAND,
                 font: str = "grotesk", weight: int = 500, legend: float = 15, position: str = "top-left",
                 shifted: bool = True, unit: float = 54, gap: float = 1, radius: float = 6, padding: float = 22,
                 case_radius: float = 18, backlight: bool = False, glow: str = "#7df9ff") -> svg.Document:
    """Draw the keyboard into *doc*, size the page to it and make the keys type *typed*."""
    if THEMES[theme]:
        doc.theme = svg.Theme.load(THEMES[theme])
    palette = doc.theme.palette
    tint = svg.Color.parse(accent)
    light = svg.Color.parse(glow)
    colors = {"alpha": (palette["alpha"], palette["alpha_side"], palette["legend"]),
              "mod": (palette["mod"], palette["mod_side"], palette["mod_legend"]),
              "accent": (tint, tint.shade(0.25), tint.readable())}
    colors["space"] = colors["alpha"]
    accented = HIGHLIGHTS[highlight] | ALWAYS_ACCENT
    style = Style(size=unit, radius=radius, profile=profile, font=FONTS[font], weight=weight, legend=legend,
                  position=position, shifted=shifted, glow=light if backlight else None)

    def make_key(key: dict[str, str]) -> svg.Element:
        kind = "accent" if key["label"].upper() in accented else key["kind"]
        top, side, ink = colors[kind]
        return keycap(key["label"], key["shift"], top=top, side=side, ink=ink, style=style)

    keys, found = keyboard(layout, make_key, unit=unit, gap=gap, iso=iso)
    strip = badge(brand, size=max(unit * 0.24, 10), font=FONTS[font],
                  lights=(light if backlight else tint, palette["plate"]))
    body = case(keys, strip, padding=padding, radius=case_radius, glow=light if backlight else None)
    doc += body
    doc.fit(padding=PAGE)

    presses = [found[letter][0] for letter in typed.upper() if letter in found]
    for step, cap in enumerate(presses):
        cap.animate.apply(press, depth=unit * 0.06, begin=TYPE_START + step * TYPE_STEP)
    return doc


# %%
if __name__ == "__main__":
    print(*svg.Project.load().build(), sep="\n")
