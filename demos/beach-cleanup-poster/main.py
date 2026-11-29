"""# Beach clean-up

An A4 print poster inviting people to a beach clean-up, drawn in millimetres: `size = "a4"` in
`svgwriter.toml` makes every coordinate below a millimetre, so the PDF prints at true size and the PNG comes
out at 300 dpi.
"""

# %%
from components import bring, footer, header, landscape, route, schedule

import svgwriter as svg

DISPLAY = svg.Typeface("serif")       # the title face; drop an OFL font into assets/fonts to change it
TEXT = svg.Typeface("sans-serif")     # captions and labels
MARGIN = 16
PROJECT_URL = "https://wzjoriv.github.io/svgwriter"   # the credit links back to the docs
SIGNUP_URL = "https://oceanconservancy.org/work/plastics/cleanups-icc/"   # International Coastal Cleanup: find one near you
ORGANISER = "Organised by Coastwatch Volunteers  ·  find a clean-up near you at oceanconservancy.org"
HORIZON = 96                          # where the sky meets the sea
SHORE = 166                           # where the sea meets the details
STOPS = (("Car park", 26, 150), ("Lifeguard flag", 70, 136), ("Dunes", 118, 154), ("Rock pools", 160, 132),
         ("North end", 192, 146))

themes = {
    "project": {},
    "night": {"background": "#0f1b24", "foreground": "#eef2f4", "muted": "#9fb0b8", "border": "#33505f"},
    "blueprint": {"background": "#16397a", "foreground": "#e8f0ff", "muted": "#a9c1ee", "border": "#4f78c4",
                  "primary": "#7fb0ff", "secondary": "#ffd166", "accent": "#ffffff"},
    "mint": {"background": "#eaf6ef", "foreground": "#17342a", "muted": "#58786a", "border": "#b6d6c4",
             "primary": "#1b7f5c", "secondary": "#d9822b", "accent": "#f2c14e"},
}
ACCENTS = ("primary", "secondary", "accent")

# %% [markdown]
# `components/` draws the parts: `landscape` paints the sky and the sea with gradients and rolls the `waves`
# pattern across the water, `header` sets the title and the date panel, and the walk along the beach is a
# dashed `route` with markers sized in stroke widths. Under the sea, an `HStack` of drawn icons says
# what to bring, a `Grid` read from `assets/data/schedule.csv` gives the morning's plan, and `footer` carries
# the sign-up and credit links. Every colour is a palette entry or a role in `theme.toml`. The controls
# restyle the poster (theme and accent hue) and change the event's title, date, time and place.

# %%
@svg.widgets.controls(
    theme=svg.widgets.Segmented(list(themes), value="project"),
    hue=svg.widgets.Slider(-180, 180, step=5, value=0, format="{:.0f}°", label="accent hue shift"),
    title=svg.widgets.Text("Beach Clean-Up"),
    date=svg.widgets.Text("Saturday 14 March 2026"),
    time=svg.widgets.Text("9:00 – 12:00"),
    place=svg.widgets.Text("Long Strand, by the lifeguard flag"),
)
def poster(doc: svg.Document, *, theme: str = "project", hue: float = 0, title: str = "Beach Clean-Up",
           date: str = "Saturday 14 March 2026", time: str = "9:00 – 12:00",
           place: str = "Long Strand, by the lifeguard flag") -> svg.Document:
    """Draw the invitation in the chosen theme, with its accent colours turned *hue* degrees."""
    if theme != "project":
        doc.theme = doc.theme.replace(palette=themes[theme])
    if hue:
        palette = doc.theme.palette
        doc.theme = doc.theme.replace(palette={name: palette[name].hue_shift(hue) for name in ACCENTS})
    box = doc.root.get("viewBox")
    width, height = box.width, box.height
    doc.rect(0, 0, width, height).as_role("background")

    doc += landscape(width, horizon=HORIZON, shore=SHORE)
    doc += header(title, date=date, time=time, place=place, x=MARGIN, width=width - 2 * MARGIN - 44,
                  display=DISPLAY, family=TEXT)
    doc += route(STOPS, family=TEXT)
    doc.text("We meet at the flag and walk the beach together", x=MARGIN, y=SHORE - 4,
             font_family=TEXT).as_role("caption", "on_photo")

    doc.text("What to bring", x=MARGIN, y=SHORE + 13, font_family=DISPLAY).as_role("subtitle")
    items = bring(width - 2 * MARGIN, family=TEXT, gap=6)
    items.top_left = (MARGIN, SHORE + 18)
    doc += items

    doc.text("The morning", x=MARGIN, y=SHORE + 60, font_family=DISPLAY).as_role("subtitle")
    plan = schedule(width - 2 * MARGIN, family=TEXT, gap=2)
    plan.matrix = svg.Matrix.translate(MARGIN, SHORE + 66)
    doc += plan

    doc.text("Gloves, bags and tea are provided.", x=MARGIN, y=height - 30, font_family=TEXT,
             font_weight="bold").as_role("text")
    doc += footer(ORGANISER, signup=SIGNUP_URL, credit=PROJECT_URL, width=width, y=height - 20, margin=MARGIN,
                  family=TEXT)
    return doc


# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
