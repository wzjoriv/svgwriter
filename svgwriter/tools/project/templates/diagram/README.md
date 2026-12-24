# {{ project_name }}

A diagram made with [svgwriter](https://github.com/wzjoriv/svgwriter), started from the `{{ preset }}`
preset: steps and links read from a TOML file, drawn as boxes and arrows on a grid.

```
svgwriter preview    # a browser page that redraws on every save, also when flow.toml changes
svgwriter build      # output/{{ project_name }}.svg, .png and .pdf
```

## Layout

| Path | What it holds |
|---|---|
| `svgwriter.toml` | Size, theme, entry and outputs |
| `main.py` | The entry, `build(doc)`: puts a box per step on a grid and an arrow per link |
| `flow.py` | Reads `assets/data/flow.toml` into steps and links |
| `components/boxes.py` | `box` (a rounded box that fits its label) and `link` (an arrow that joins two boxes and follows them) |
| `theme.toml` | Palette, fonts and the `box`, `text` and arrow roles |
| `assets/data/flow.toml` | The diagram itself: steps with grid places, and links |
| `output/` | Build results (not committed) |

## Changing it

- The diagram: edit `assets/data/flow.toml`; the grid grows to fit the columns and rows used.
- Graphs from networkx, igraph or rustworkx: `svg.graphs.draw(graph, layout="spring")` lays one out and
  returns a group to add to the page (`pip install "pysvgwriter[graph]"`).
- Colors and fonts: edit `theme.toml`; the code only names roles.
