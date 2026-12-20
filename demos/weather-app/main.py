"""# Weather app

*Breezely*, a weather app concept: three phone screens (today, the week ahead and a rain radar), the next 24
hours as a chart, and the region in 3D. The screens are layouts (`VStack`, `HStack`, `Grid`, `Overlay`) inside
a phone frame drawn from rounded rectangles; the icons are circles merged with `svg.ops.union`. The chart is a
`svg.charts.Plot` with the rain on a second axis, and the 3D map is one `scene3d.surface` height field whose
cells take a temperature color from `svg.batch.colormap`, with the towns pinned on it by `View3D.project`. Rain
falls under the big icon and the radar's rain cells drift, on a seamless loop.
"""

# %%
import csv

from animations import drift, fall
from components import forecast, hourly_chart, phone, radar, terrain, today

import svgwriter as svg

APP = "Breezely"
CITY = "Port Halden"
SITE = "https://example.org"
WIDTH = 1340
"""The sheet's width; its height follows what is on it."""
SIDE = 56
"""Margin around the sheet."""
GAP = 44
"""Room between the phones and between the panels."""
LOOP = 2.0
"""Seconds before the scene repeats at normal speed."""
RAMP = ["#3b4cc0", "#5aa5e6", "#9fe0c8", "#f6e27a", "#f39a4c", "#d9483b"]
"""The temperature colors, cold to warm, of the range bars and the 3D map."""


def rows(name: str) -> list[dict[str, str]]:
    """The rows of ``assets/data/<name>.csv``."""
    with svg.Project.current().asset(f"data/{name}.csv").open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


# %% [markdown]
# The data lives in `assets/data/`: `hourly.csv` (the next 24 hours), `daily.csv` (the week) and `towns.csv`
# (where each town sits on the map, -1 to 1 across and down, and its temperature now). `components/` draws the
# parts; the scene below lays them out on one sheet and sets the rain moving with the `fall` and `drift`
# per-frame animations from `animations/`.

# %%
def panel(title: str, note: str, body: svg.Element, *, width: float) -> svg.VStack:
    """A rounded card with a heading and a line under it above *body*."""
    return svg.VStack(svg.text(title, font_size=22, font_weight="bold").as_role("heading"),
                      svg.text(note, font_size=14).as_role("caption"), body, gap=8, width=width, padding=24,
                      corner_radius=28, fill="panel")


def ramp_legend(low: float, high: float, *, width: float) -> svg.HStack:
    """The temperature colors as a bar between its two ends."""
    bar = svg.rect(0, 0, width, 10, rx=5, fill=svg.gradients.blend(*RAMP))
    return svg.HStack(svg.text(f"{low:.0f}°", font_size=13).as_role("caption"), bar,
                      svg.text(f"{high:.0f}°", font_size=13).as_role("caption"), gap=10, align="center")


class WeatherApp(svg.video.Scene):
    """The three screens in phones above the hourly chart and the 3D region, with rain falling and drifting."""

    width, height = WIDTH, 1500
    fps = 12
    loop = True

    def __init__(self, city: str = CITY, speed: float = 1.0, rain: bool = True) -> None:
        self.city, self.rain = city, rain
        self.duration = LOOP / speed
        super().__init__()

    def build(self, doc: svg.Document) -> None:
        backdrop = doc.rect(0, 0, self.width, self.height).as_role("background")
        hours, days, towns = rows("hourly"), rows("daily"), rows("towns")
        palette = doc.theme.palette
        sky = svg.gradients.blend(palette["sky_top"], palette["sky_bottom"], angle=90)
        now, streaks = today(self.city, hours[0], hours, low=days[0]["low"], high=days[0]["high"], href=SITE)
        week = forecast(self.city, days, ramp=RAMP)
        region, cells = radar(towns)
        phones = svg.HStack(phone(now, backdrop=sky), phone(week, backdrop=sky), phone(region, backdrop=sky),
                            gap=GAP, align="start")
        inner = self.width - 2 * SIDE
        half = (inner - GAP) / 2
        chart = hourly_chart(hours, width=half - 48, height=300)
        coast = max(float(row["temperature"]) for row in towns)
        view, marks = terrain(towns, ramp=RAMP, sea=palette["sea"], coast_temperature=coast, width=half - 48,
                              height=330)
        charts = panel("Next 24 hours", "Temperature and rain each hour", svg.VStack(chart, chart.legend(direction="horizontal"), gap=10,
                       align="center", width=half - 48), width=half)
        relief = panel("Across the region", "Ground temperature now, colder up on the hills",
                       svg.VStack(svg.Group(view, *marks), ramp_legend(coast - 22, coast + 4, width=180), gap=6,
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
# The controls: the city on the screens, how fast the rain falls and drifts, and whether it moves at all. The
# function bakes the scene into an animated document, so `svgwriter preview` shows the form and plays the result,
# and `svg.explore` does the same in a notebook.

# %%
@svg.widgets.controls(
    city=svg.widgets.TextInput(),
    speed=svg.widgets.Slider(0.5, 2, step=0.25),
    rain=svg.widgets.Toggle(label="moving rain"),
)
def weather_app(doc: svg.Document, *, city: str = CITY, speed: float = 1.0, rain: bool = True) -> svg.Document:
    """The sheet for these controls, baked into an animated document."""
    return WeatherApp(city, speed, rain).bake()


# %%
if __name__ == "__main__":
    print(*svg.Project.current().build(), sep="\n")
