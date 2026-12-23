# Weather app

![The weather app demo's output](../../docs/_static/demos/weather-app.gif)

*Breezely*: a concept for a weather app, shown as three phone screens above two panels, for Lawrence,
Massachusetts, Lahore, Pakistan or Baní, Peravia, Dominican Republic, with the real towns around each. The weather
is made-up sample data, in °F for Lawrence and °C for the others. Rain falls under the big icon and the radar's
rain cells drift, on a seamless loop.

What it shows:

- The screens as layouts inside the built-in dark phone mockup, `svg.mockups.Phone` (`components/phone.py`): a big
  temperature, an icon and an hourly strip in an `HStack`, with detail tiles in a `Grid` (`components/today.py`);
  the week as rows with range bars whose colors come from a `svg.colors.Colormap` of your own colors
  (`components/forecast.py`); and a rain radar with blurred rain cells, towns, a time line and a legend over a
  coastline drawn with `smooth()` through points along the shore (`components/radar.py`). Its time line is a
  scrub, `knob.interact.scrub(track, steps=9)`: in the web page the knob drags along the bar and snaps to the
  quarter hours, moving the rain with it; in the SVG a click on the bar jumps to that quarter hour.
- Weather icons from circles merged with `svg.ops.union` and cut with `svg.ops.difference` (`components/icons.py`).
- The next 24 hours as a `svg.charts.Plot`: the temperature as a smooth line (`curve="smooth"`) with markers
  over the rain as bars on a second axis (`right=`), with a horizontal legend (`components/hourly.py`).
- The region in 3D (`components/terrain.py`): one `scene3d.surface` height field whose cells take a temperature
  color read from the same colormap (`colormap.at(temperatures)` as `face_colors=`, keyed by a `svg.charts.ColorBar`), a
  flat sea plane that draws the coastline where it meets the hills (Baní's, on the Caribbean), and the towns pinned on the ground with
  `View3D.project`.
- `fall` and `drift`, per-frame animations from `animations/`, attached to the rain streaks and the rain cells.
- The data in `assets/data/`: `places.csv` (units, details and map settings of each place) and a folder for each
  place with `hourly.csv`, `daily.csv`, `towns.csv`, `roads.csv` and `cells.csv`; every color is a palette entry or
  role in `theme.toml`.

Controls (`svgwriter preview` shows them as a form): the `place` on all the screens and panels, the `speed` of the rain, and
`rain` to stop it moving. The defaults give the sheet `svgwriter build` writes.

Open the notebook, [weather-app.ipynb](weather-app.ipynb), to see the demo step by step with its pictures; run
it to get a panel for the controls.

```console
$ svgwriter preview    # the sheet, playing
$ svgwriter build      # output/weather-app.svg (animated), .html (the radar's time line drags), .gif and .png
```
