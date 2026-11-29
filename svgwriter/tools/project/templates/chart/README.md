# {{ project_name }}

A chart made with [svgwriter](https://github.com/wzjoriv/svgwriter), started from the `{{ preset }}`
preset: a line chart drawn from a CSV file with svgwriter's own shapes, so every part stays editable.

```
svgwriter preview    # a browser page that redraws on every save, also when the CSV changes
svgwriter build      # output/{{ project_name }}.svg, .png and .pdf
```

## Layout

| Path | What it holds |
|---|---|
| `svgwriter.toml` | Size, theme, entry and outputs |
| `main.py` | The entry, `build(doc)`: title, chart, the latest value and the source |
| `data.py` | Reads `assets/data/visits.csv` into points |
| `components/line_chart.py` | Grid, value labels, area, line and points; returns the line and points |
| `theme.toml` | Palette, fonts and the chart's roles (`line`, `area`, `highlight`, ...) |
| `assets/data/visits.csv` | The numbers |
| `output/` | Build results (not committed) |

## Changing it

- The numbers: edit `assets/data/visits.csv` (keep the `month,visits` header, or change `data.py`); the value
  axis rounds up to the next tick.
- Colours and fonts: edit `theme.toml`; the code only names roles.
