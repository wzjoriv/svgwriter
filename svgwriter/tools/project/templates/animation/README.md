# {{ project_name }}

An animation made with [svgwriter](https://github.com/wzjoriv/svgwriter), started from the `{{ preset }}`
preset: a `Scene` with a fading title, dots that rise one after another and a bar that grows every frame.

```
svgwriter preview              # the animated SVG in a browser page that redraws on every save
svgwriter build                # output/{{ project_name }}.gif and .svg
svgwriter build --format mp4   # a video, when ffmpeg is installed
```

## Layout

| Path | What it holds |
|---|---|
| `svgwriter.toml` | Entry (`main:scenes`), theme and outputs (GIF frame rate and scale) |
| `main.py` | The entry: `scenes`, the scenes the build renders |
| `scenes/intro.py` | `Intro`: `build` draws once, `update(seconds)` changes it every frame |
| `components/` | `title_block`, which returns the block and its lines |
| `animations/` | `rise`, a SMIL preset of this project (`@svg.registry.animation`) |
| `theme.toml` | Palette, fonts and role styles |
| `assets/` | `fonts/` (registered before every build), `images/`, `data/` |
| `output/` | Build results (not committed) |

## Changing it

- Length and frame rate: `duration` and `fps` on the scene; the GIF's own `fps` and `scale` in `svgwriter.toml`.
- SMIL or Python: SMIL presets (`element.animate.<name>()`) stay in the SVG and play in a browser; what
  `update` changes is baked into SMIL for the SVG and drawn frame by frame for the GIF and video.
- Colours and fonts: edit `theme.toml`; the code only names roles.
