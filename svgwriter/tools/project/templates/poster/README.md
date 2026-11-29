# {{ project_name }}

An A4 poster made with [svgwriter](https://github.com/wzjoriv/svgwriter), started from the `{{ preset }}`
preset: a title, a bar chart read from a CSV file and an animated badge, drawn in millimetres.

```
svgwriter preview              # a browser page that redraws on every save
svgwriter build                # output/{{ project_name }}.pdf, .svg and .png
svgwriter build --format pdf   # one format only
```

## Layout

| Path | What it holds |
|---|---|
| `svgwriter.toml` | Size (`a4`: coordinates are millimetres), theme, entry and outputs |
| `main.py` | The entry, `build(doc)`: arranges the pieces |
| `data.py` | Reads `assets/data/values.csv` into rows |
| `components/` | `title_block` and `bar_chart`; each returns the elements it made |
| `animations/` | `rise`, the badge's animation (`@svg.registry.animation`) |
| `theme.toml` | Palette, fonts (sizes in millimetres) and role styles |
| `assets/` | `data/` (the CSV), `fonts/` (registered before every build), `images/` |
| `output/` | Build results (not committed) |

## Changing it

- The numbers: edit `assets/data/values.csv`; the chart rescales to the tallest value.
- Colours and fonts: edit `theme.toml`. The code only names roles (`shape`, `accent`, `caption`).
- Paper: `size = "a3"` or `"letter"` in `svgwriter.toml`; `svgwriter sizes` lists them all.
