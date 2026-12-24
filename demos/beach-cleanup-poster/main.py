"""# Beach clean-up

An A4 print poster inviting people to a beach clean-up, drawn in millimeters: `size = "a4"` in
`svgwriter.toml` makes every coordinate below a millimeter, so the PDF prints at true size and the PNG comes
out at 300 dpi.
"""

# %%
from components import bring, footer, header, landscape, route, schedule

import svgwriter as svg

DISPLAY = svg.Typeface("serif")
"""The title face; drop an OFL font into ``assets/fonts`` to change it."""
TEXT = svg.Typeface("sans-serif")
MARGIN = 16
PROJECT_URL = "https://wzjoriv.github.io/svgwriter"
SIGNUP_URL = "https://example.org/cleanups"
ORGANIZER = "Organized by Shoreline Volunteers  ·  find a clean-up near you at example.org"
HORIZON = 96
"""Where the sky meets the sea."""
SHORE = 134
"""Where the sea meets the sand."""
SAND = 172
"""Where the sand meets the paper."""
STOPS = (("Parking lot", 0.12, 0.62), ("Lifeguard flag", 0.33, 0.5), ("Dunes", 0.56, 0.68), ("Rock pools", 0.76, 0.42),
         ("North end", 0.91, 0.58))
"""Each stop of the walk: its name and where it lies on the sand, as shares of the page width and of the sand band."""
ACCENTS = ("primary", "secondary", "accent")

# %% [markdown]
# `components/` draws the parts, each built from simple shapes and placed from the page's proportions. `landscape`
# paints the sky and the sea with gradients and sets the sun on the horizon as a circle cut by the sky (`&`), with
# halos the same way and a shimmer of bars placed under its center; the sand is a `wave` closed down to the paper,
# and the wet band under the surf is that shape minus itself moved down (`-`). The walk is a smooth curve through
# stops given as shares of the sand band, and the lifeguard flag is one rectangle split by another. Under the sand,
# an `HStack` of icons says what to bring, each a union of rounded rectangles, circles and ellipses with cuts
# taken out; a `Grid` read from `assets/data/schedule.csv` gives the morning's plan, and `footer` carries the
# sign-up and credit links. Every color is a palette entry or a role in the theme files listed under `[themes]`
# in `svgwriter.toml`. The controls restyle the poster (theme and accent hue) and change the event's title, date,
# time and place.

# %%
@svg.widgets.controls(
    theme=svg.widgets.ThemePicker(),
    hue=svg.widgets.Slider(-180, 180, step=5, format="{:.0f}°", label="accent hue shift"),
    title=svg.widgets.TextInput(),
    date=svg.widgets.TextInput(),
    time=svg.widgets.TextInput(),
    place=svg.widgets.TextInput(),
)
def poster(doc: svg.Document, *, theme: svg.Theme | None = None, hue: float = 0, title: str = "Beach Clean-Up",
           date: str = "Saturday, March 14, 2026", time: str = "9:00 am – 12:00 pm",
           place: str = "Long Strand, by the lifeguard flag") -> svg.Document:
    """Draw the invitation in the chosen theme, with its accent colors turned *hue* degrees."""
    if theme is not None:
        doc.theme = theme
    if hue:
        palette = doc.theme.palette
        doc.theme = doc.theme.replace(palette={name: palette[name].hue_rotate(hue) for name in ACCENTS})
    width, height = doc.view_box.width, doc.view_box.height
    doc.rect(0, 0, width, height).as_role("background")

    doc += landscape(width, horizon=HORIZON, shore=SHORE, sand=SAND)
    doc.add(header(title, date=date, time=time, place=place, display=DISPLAY, family=TEXT)).place(
        MARGIN, 18, at="top_left")
    doc += route(STOPS, area=svg.BBox(0, SHORE, width, SAND - SHORE), family=TEXT)
    doc.text("We meet at the flag and walk the beach together", x=MARGIN, y=SAND - 3,
             font_family=TEXT).as_role("caption")

    bring_title = doc.text("What to bring", font_family=DISPLAY).as_role("subtitle")
    bring_title.place(MARGIN, SAND + 13, at="bottom_left")
    items = bring(width - 2 * MARGIN, family=TEXT, gap=6).below(bring_title, gap=5, align="left")
    doc += items

    plan_title = doc.text("The morning", font_family=DISPLAY).as_role("subtitle").below(items, gap=6, align="left")
    plan = schedule(width - 2 * MARGIN, family=TEXT, gap=2).below(plan_title, gap=6, align="left")
    doc += plan

    doc.text("Gloves, bags and tea are provided.", font_family=TEXT, font_weight="bold").as_role("text").below(
        plan, gap=6, align="left")
    doc.add(footer(ORGANIZER, signup=SIGNUP_URL, credit=PROJECT_URL, width=width - 2 * MARGIN,
                   family=TEXT)).place(MARGIN, height - 8, at="bottom_left")
    return doc


# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
