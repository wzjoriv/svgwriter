# {{ project_name }}

Social media cards made with [svgwriter](https://github.com/wzjoriv/svgwriter), started from the
`{{ preset }}` preset: one design drawn as a 1200 x 630 link preview and a 1080 x 1080 square post.

```
svgwriter preview              # both cards in a browser page that redraws on every save
svgwriter build                # output/{{ project_name }}-link.png, -square.png and their SVGs
```

## Layout

| Path | What it holds |
|---|---|
| `svgwriter.toml` | Entry (`main:cards`), the link card's size, theme and outputs |
| `main.py` | The entry: `cards`, one page function per format, named by its key |
| `content.py` | Reads the words from `assets/data/post.toml` |
| `components/card.py` | The card, laid out from the page's size; returns its parts |
| `theme.toml` | Palette, fonts and role styles (`eyebrow` is this project's own role) |
| `assets/` | `data/post.toml` (the words), `fonts/` (registered before every build), `images/` |
| `output/` | Build results (not committed) |

## Changing it

- The words: edit `assets/data/post.toml`.
- Another format: add a function that returns `svg.Document(size="instagram-story")` (or any name from
  `svgwriter sizes`) and add it to `cards` under a new key.
- Colours and fonts: edit `theme.toml`; the code only names roles.
