"""# Keyboard kit

A mechanical keyboard from layout groups: each keycap is a `Grid` cell with its legends in a `VStack`, the
keys sit on a quarter-unit `Grid` read from a layout file in `assets/data/`, and the case stacks a badge
strip above the key well. Below it, the same keyboard stands in a 3D product shot: `scene3d` keycaps with the
flat keyboard's legends mapped onto their tops. Every control re-lays out or restyles both.
"""

# %%
from components import ALWAYS_ACCENT, HIGHLIGHTS, LAYOUTS, PROFILES, Style, badge, case, keyboard, keycap
from components.product import product_shot

import vecscript as vs

BRAND = "vecscript"
"""The name on the badge, and the word the keys type in the SVG."""
ACCENTS = {name: vs.Color.from_string(code) for name, code in {"coral": "#f0603c", "teal": "#0f9b8e", "indigo": "#5b5bd6",
                                                          "amber": "#e8a317", "graphite": "#4b4f58"}.items()}
GLOW = vs.Color.from_string("#7df9ff")
"""The backlight's starting color."""
FONTS = {"grotesk": "'Segoe UI', Helvetica, Arial, sans-serif",
         "mono": "'JetBrains Mono', Consolas, 'DejaVu Sans Mono', Menlo, monospace",
         "serif": "Georgia, 'Times New Roman', serif",
         "rounded": "'Arial Rounded MT Bold', 'Nunito', 'Varela Round', sans-serif"}
WEIGHTS = {"light": 300, "regular": 400, "medium": 500, "bold": 700}
TYPE_START = 1.0
"""Seconds before the first key press."""
TYPE_STEP = 0.3
"""Seconds between key presses."""
PAGE = 24
"""Margin around the keyboard, and the gap above the product shot."""

# %% [markdown]
# The controls: rows of buttons for the theme, layout, keycap profile and legends, sliders for the sizes,
# toggles for the shifted legends and the backlight, color pickers for the accent and the glow, and text for
# the badge and the word the keys type, and a toggle for the 3D product shot.

# %%
@vs.widgets.controls(
    theme=vs.widgets.ThemePicker(),
    layout=vs.widgets.Dropdown(list(LAYOUTS)),
    iso=vs.widgets.Toggle(label="ISO (tall Enter, short Shift)"),
    profile=vs.widgets.Segmented(list(PROFILES), label="keycap profile"),
    accent=vs.widgets.SwatchPicker(ACCENTS),
    highlight=vs.widgets.Segmented(list(HIGHLIGHTS), label="accent keys"),
    brand=vs.widgets.TextInput(label="badge"),
    typed=vs.widgets.TextInput(label="typed word"),
    font=vs.widgets.Segmented(list(FONTS), label="legend font"),
    weight=vs.widgets.Segmented(WEIGHTS, label="legend weight"),
    legend=vs.widgets.Slider(8, 24, step=1, label="legend size"),
    position=vs.widgets.Segmented(["top-left", "center"], label="legend position"),
    shifted=vs.widgets.Toggle(label="shifted legends"),
    unit=vs.widgets.Slider(36, 72, step=2, label="key size"),
    gap=vs.widgets.Slider(0, 6, step=0.5, label="key gap"),
    radius=vs.widgets.Slider(0, 16, step=1, label="keycap radius"),
    padding=vs.widgets.Slider(8, 48, step=1, label="case padding"),
    case_radius=vs.widgets.Slider(0, 40, step=1, label="case radius"),
    backlight=vs.widgets.Toggle(),
    glow=vs.widgets.ColorPicker(label="backlight color"),
    shot=vs.widgets.Toggle(label="3D product shot"),
)
def keyboard_kit(doc: vs.Document, *, theme: vs.Theme | None = None, layout: str = "65%", iso: bool = False,
                 profile: str = "high",
                 accent: vs.Color = ACCENTS["coral"], highlight: str = "none", brand: str = BRAND, typed: str = BRAND,
                 font: str = "grotesk", weight: int = 500, legend: float = 15, position: str = "top-left",
                 shifted: bool = True, unit: float = 54, gap: float = 1, radius: float = 6, padding: float = 22,
                 case_radius: float = 18, backlight: bool = False, glow: vs.Color = GLOW,
                 shot: bool = True) -> vs.Document:
    """Draw the keyboard into *doc* (with the product shot below it when *shot* is set), size the page to it and
    make the keys type *typed*.

    The keyword defaults are the controls' starting values. *theme* is one of the ``[themes]`` in
    ``vecscript.toml`` (None keeps the project theme); *accent* and *glow* are colors.
    """
    if theme is not None:
        doc.theme = theme
    palette = doc.theme.palette
    colors = {"alpha": (palette["alpha"], palette["alpha_side"], palette["legend"]),
              "mod": (palette["mod"], palette["mod_side"], palette["mod_legend"]),
              "accent": (accent, accent.shade(0.25), accent.readable())}
    colors["space"] = colors["alpha"]
    accented = HIGHLIGHTS[highlight] | ALWAYS_ACCENT
    style = Style(size=unit, radius=radius, profile=profile, font=FONTS[font], weight=weight, legend=legend,
                  position=position, shifted=shifted, glow=glow if backlight else None)

    def paint(key: dict[str, str]) -> tuple[vs.Color, vs.Color, vs.Color]:
        return colors["accent" if key["label"].upper() in accented else key["kind"]]

    def make_key(key: dict[str, str]) -> vs.Element:
        top, side, ink = paint(key)
        return keycap(key["label"], key["shift"], top=top, side=side, ink=ink, style=style,
                      width=float(key["width"]), gap=gap)

    keys, found = keyboard(layout, make_key, unit=unit, gap=gap, iso=iso)
    strip = badge(brand, size=max(unit * 0.24, 10), font=FONTS[font],
                  lights=(glow if backlight else accent, palette["plate"]))
    body = case(keys, strip, padding=padding, radius=case_radius, glow=glow if backlight else None)
    if shot:
        body.settle()
        photo = product_shot(layout, paint, style=style, palette=palette, brand=brand, iso=iso,
                             lights=(glow if backlight else accent, palette["plate"]), width=body.bbox.width,
                             glow=glow if backlight else None)
        doc += vs.VStack(body, photo, gap=PAGE, sizing="geometry")
    else:
        doc += body
    doc.fit_to_content(padding=PAGE)

    presses = [found[letter][0] for letter in typed.upper() if letter in found]
    for step, cap in enumerate(presses):
        cap.animate.press(depth=unit * 0.06, begin=TYPE_START + step * TYPE_STEP)
    return doc


# %%
if __name__ == "__main__":
    print(*vs.Project.current().build(), sep="\n")
