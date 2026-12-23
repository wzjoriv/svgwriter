"""# Weather app

*Breezely*, a weather app concept: three phone screens (today, the week ahead and a rain radar), the next 24
hours as a chart, and the region in 3D. The screens are layouts (`VStack`, `HStack`, `Grid`, `Overlay`) inside
the built-in phone mockup (`svg.mockups.Phone`, dark); the icons come from the built-in catalog (`svg.icon`), filled,
each named part colored by a theme role. The chart is a `svg.charts.Plot` with the rain on a second axis, and the 3D map is one `scene3d.surface` height field whose
cells take a temperature color from a `svg.colors.Colormap`, keyed by a `svg.charts.ColorBar`, with the towns pinned on it by `View3D.project`. Rain
falls under the big icon and the radar's rain cells drift, on a seamless loop.
"""

# %%
import csv

from animations import drift, fall
from components import forecast, hourly_chart, phone, radar, scrubber, terrain, today

import svgwriter as svg

APP = "Breezely"
PLACE = "Lawrence, Massachusetts"
PLACES = (PLACE, "Lahore, Pakistan", "Baní, Peravia, Dominican Republic")
"""The places to choose from, as `places.csv` names them."""
SITE = "https://example.org"
WIDTH = 1340
"""The sheet's width; its height follows what is on it."""
SIDE = 56
"""Margin around the sheet."""
GAP = 44
"""Room between the phones and between the panels."""
LOOP = 2.0
"""Seconds before the scene repeats at normal speed."""
COLORMAP = svg.colors.Colormap(["#3b4cc0", "#5aa5e6", "#9fe0c8", "#f6e27a", "#f39a4c", "#d9483b"])
"""The temperature colors, cold to warm, of the range bars and the 3D map."""


def rows(name: str) -> list[dict[str, str]]:
    """The rows of ``assets/data/<name>.csv``."""
    with svg.Project.current().asset(f"data/{name}.csv").open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def places() -> dict[str, dict[str, str]]:
    """The places of ``assets/data/places.csv`` by label: their units, sky, details and map settings."""
    return {row["label"]: row for row in rows("places")}


# %% [markdown]
# The data lives in `assets/data/`: `places.csv` (the places to choose from, with their units and details) and,
# in a folder for each place, `hourly.csv` (the next 24 hours), `daily.csv` (the week), `towns.csv` (where each
# town near it sits on the map, -1 to 1 across and then down, and its temperature now), `roads.csv` and
# `cells.csv` (the rain cells). It is sample data for the look of the screens, not a forecast. `components/` draws the
# parts; the scene below lays them out on one sheet and sets the rain moving with the `fall` and `drift`
# per-frame animations from `animations/`.

# %%
def panel(title: str, note: str, body: svg.Element, *, width: float) -> svg.VStack:
    """A rounded card with a heading and a line under it above *body*."""
    return svg.VStack(svg.text(title, font_size=22, font_weight="bold").as_role("heading"),
                      svg.text(note, font_size=14).as_role("caption"), body, gap=8, width=width, padding=24,
                      corner_radius=28, fill="panel")


class WeatherApp(svg.video.Scene):
    """The three screens in phones above the hourly chart and the 3D region, with rain falling and drifting."""

    width, height = WIDTH, 1500
    fps = 12
    loop = True

    def __init__(self, place: str = PLACE, speed: float = 1.0, rain: bool = True) -> None:
        self.place, self.rain = place, rain
        self.duration = LOOP / speed
        super().__init__()

    def build(self, doc: svg.Document) -> None:
        doc.color_scheme = "light"  # the sheet keeps its light side in dark viewers; the phones show the dark one
        backdrop = doc.rect(0, 0, self.width, self.height).as_role("background")
        info = places()[self.place]
        folder = info["slug"]
        hours, days, towns = (rows(f"{folder}/{name}") for name in ("hourly", "daily", "towns"))
        roads, storms = rows(f"{folder}/roads"), rows(f"{folder}/cells")
        palette = doc.theme.palette
        sky = svg.gradients.blend(palette["sky_top"], palette["sky_bottom"], angle=90)
        now, streaks = today(info, hours, low=days[0]["low"], high=days[0]["high"], href=SITE)
        week = forecast(info, days, colormap=COLORMAP)
        region, cells = radar(info, towns, roads, storms)
        phones = svg.HStack(phone(now, backdrop=sky), phone(week, backdrop=sky), phone(region, backdrop=sky),
                            gap=GAP, align="start")
        inner = self.width - 2 * SIDE
        half = (inner - GAP) / 2
        chart = hourly_chart(info, hours, width=half - 48, height=300)
        coast = max(float(row["temperature"]) for row in towns)
        lapse = float(info["lapse"])
        heat = COLORMAP.rescale(coast - lapse, coast + lapse * 0.18)
        view, marks = terrain(info, towns, colormap=heat, sea=palette["sea"], width=half - 48,
                              height=330)
        charts = panel("Next 24 hours", "Temperature and rain each hour", svg.VStack(chart, chart.legend(direction="horizontal"), gap=10,
                       align="center", width=half - 48), width=half)
        relief = panel("Across the region", info["terrain_note"],
                       svg.VStack(svg.Group(view, *marks), svg.charts.ColorBar(heat, size=220, format="{:.0f}°"), gap=6,
                                  align="center", width=half - 48), width=half)
        brand = svg.text(APP, font_size=34, font_weight="bold").as_role("title")
        brand.link(SITE, target="_top")
        header = svg.HStack(svg.VStack(brand, svg.text("A weather app concept, drawn with svgwriter", font_size=16)
                                       .as_role("caption"), gap=4),
                            svg.Spacer(), svg.text("Today  ·  7 days  ·  Radar", font_size=16).as_role("caption"),
                            width=inner, align="center")
        page = svg.VStack(header, phones, svg.HStack(charts, relief, gap=GAP, align="stretch"), gap=40,
                          align="center", width=self.width, padding=(40, SIDE))
        doc += page
        doc.height = backdrop.height = page.bbox.bottom + 16
        if not self.rain:
            return
        for index, streak in enumerate(streaks):
            self.attach(streak, fall, drop=34, phase=index / len(streaks) * 1.7, period=self.duration / 2)
        for index, cloud in enumerate(cells):
            self.attach(cloud, drift, dx=18 + 6 * index, dy=6, phase=index * 1.3, period=self.duration)


# %% [markdown]
# The controls: the place on the screens, how fast the rain falls and drifts, and whether it moves at all. The
# function bakes the scene into an animated document, so `svgwriter preview` shows the form and plays the result,
# and `svg.explore` does the same in a notebook. Then the radar's time line becomes a scrub
# (`knob.interact.scrub(track)`): in the web page and the notebook the knob drags along the bar and snaps to the
# quarter hours, moving the rain with it; the plain SVG jumps to a quarter hour clicked on the bar.

# %%
@svg.widgets.controls(
    place=svg.widgets.Dropdown(list(PLACES)),
    speed=svg.widgets.Slider(0.5, 2, step=0.25),
    rain=svg.widgets.Toggle(label="moving rain"),
)
def weather_app(doc: svg.Document, *, place: str = PLACE, speed: float = 1.0, rain: bool = True) -> svg.Document:
    """The sheet for these controls, baked into an animated document, with the radar's time line as a scrub."""
    scene = WeatherApp(place, speed, rain)
    sheet = scene.bake()
    scrubber(sheet, scene.duration)
    return sheet


# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
