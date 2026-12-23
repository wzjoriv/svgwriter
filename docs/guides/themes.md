# Themes

A theme is a palette, fonts and the styles of named *roles*. Elements say what they are
(`as_role("box")`, `as_role("title")`) rather than which colors they use, and the document's theme
decides how each role looks. Changing the theme restyles the whole drawing.

```python
import svgwriter as svg

doc = svg.Document(240, 100, color_scheme="dark")
doc.rect(0, 0, 240, 100).as_role("background")
doc.text("Results", x=16, y=34).as_role("title")
doc.rect(16, 50, 90, 34, rx=6).as_role("box")
doc += svg.paths.star(200, 60, 20, 8)          # builder shapes carry roles already
doc += svg.paths.arrow(110, 67, 160, 67)

dark = doc.snapshot(0)                                  # a still of the dark one, to compare
doc.theme = "paper"                               # restyle everything
print(doc.to_string()[:200])
```

## Roles in the output

The SVG gets one `<style id="svgwriter-theme">` holding a `.role-<name>` rule for each role in use
(`arrow.head` becomes `.role-arrow-head`), and elements get the matching class. Nothing else changes, so
the file stays portable: browsers, editors and every svgwriter renderer and exporter (PNG, PDF, EPS,
PowerPoint, ...) resolve the sheet. A themed file read back with `Document.open` keeps its sheet; setting
`doc.theme` replaces the rules on output.

Corner radii and radius (`rx`, `ry`, `r`) are geometry, which SVG 1.1 style sheets cannot set, so a role
that gives them writes them as attributes on its elements instead (an `rx` set on the element wins):
`theme.replace(roles={"card": {"rx": 4}})` rounds every card less.

Measuring sees the roles too. An element in a document is measured with the document's theme, and one
not yet added with the theme in effect (an active `with theme:` block, else `default`), so a layout built
before it joins the page sizes `svg.text("Note").as_role("caption")` at the caption size. A role's
resolved values are readable while you build: `doc.theme.style("caption")["font-size"]` is `11px`.

### Element values beat roles

An element's own `fill=`, `stroke=` and other presentation values always win over its role, whichever came
first. Role rules would override plain attributes, as CSS rules do, so svgwriter keeps the element's
values in its inline `style`: `as_role` moves the ones already set there, and ones set afterwards with
`el.fill = ...`, `set` or `update` go there too.

```python
import svgwriter as svg

warn = svg.rect(0, 0, 40, 20, stroke="red").as_role("box")   # fill from the theme, stroke red
warn.fill = "gold"                                           # set after the role: still wins
print(warn.style["stroke"], warn.style["fill"], warn.classes)
```

| Where the value comes from | Wins over the role? |
| --- | --- |
| `fill=` when the element is made, then `.as_role(...)` | yes |
| `.as_role(...)`, then `el.fill = ...`, `set` or `update` | yes |
| `style=` on the element | yes |
| a fallback a library builder writes for viewers without the sheet (`svg.paths.dashed_line` writes `stroke="black"`) | no: the role restyles it |
| a plain attribute in a file read with `Document.open` | no: the file is kept as written |

To let the theme decide again, remove the value: `el.fill = None`.

Builder presets work the same way: `svg.paths.star(..., fill="gold")` keeps its gold fill and takes the
rest of the `shape` role.

A `<use>` of a defined element with a role works the same way: each copy takes the role, and a copy's own
values win. `doc.use(star, (10, 10), fill="red")` draws a red star while plain uses of the same definition
stay themed; a value set on the definition itself still wins for every copy. svgwriter writes this by
moving the role onto each `<use>` and letting the definition inherit the properties it leaves to the role.
Roles with an effect, a path effect or properties that do not inherit (`opacity`) stay on the definition.

## Standard roles

| Role | Look |
| --- | --- |
| `background`, `surface` | filled with `background` / `surface` |
| `box` | `surface` fill, thin `border` stroke |
| `card`, `raised`, `overlay` | [elevation](#elevation): rounded `surface` panels (`overlay` on `background`) floating at levels 1, 2 and 3 |
| `shape`, `accent` | filled with `primary` / `accent` (registered builder shapes default to `shape`) |
| `shadow` | filled with `shadow`; draw it offset behind a shape |
| `outline`, `grid` | unfilled, thin `border` stroke |
| `line` | unfilled, `primary` stroke |
| `arrow.line`, `arrow.head` | `foreground` stroke / fill; `arrow.head` also fills the [markers](presets.md#markers) |
| `pattern` | filled with `primary`; the shapes of [patterns](presets.md#patterns) |
| `filter.shadow`, `filter.ink` | `flood-color` `shadow` / `foreground` of shadow and outline [filters](presets.md#filters) |
| `dot` | filled with `accent`, thin `primary` ring |
| `text`, `code` | `foreground` text |
| `title` | bold `primary` text |
| `subtitle`, `caption` | `muted` text |
| `label` | bold `on_primary` text, for text on a `shape` |
| `body`, `list` | `foreground` text at the [type scale](#type-scale)'s `base` size |
| `heading.1` ... `heading.6` | bold `foreground` text, sized by the type scale (`heading.1` largest) |
| `quote` | italic `muted` text |
| `link` | underlined text in the `link` palette color (`secondary` unless a theme sets it) |
| `footnote` | `muted` text one scale step below `base` |
| `success`, `warning`, `error` | filled with the status colors |
| `mockup.*` | the parts of the [mockups](mockups.md#colors-and-dark-mockups); a dark mockup takes them from the dark side |
| `code.keyword`, `code.string`, ... | the tokens of [code blocks](mockups.md#code-blocks), from the palette |
| `ui.*` | the parts of the [interface components](ui.md#colors-and-dark-components): `ui.text`, `ui.track`, and per tone `ui.success`, `ui.success.soft`, `ui.success.ink`, ... |
| `graph.node`, `graph.edge`, `graph.arrow`, `graph.label`, `graph.edge.label` | the nodes, edges, arrowheads and labels of [drawn graphs](diagrams-and-office.md#graphs) |
| `geo.area`, `geo.line`, `geo.point` | the polygons, line strings and points of [drawn geometries](documents.md#maps-and-geometry) |

## Type scale

`[fonts.scale]` sets the size of body text (`base`) and the factor between heading levels (`ratio`).
`heading.5` and `body` are `base`, each level up multiplies by `ratio` (`heading.1` is
`base * ratio**4`), and `heading.6` and `footnote` are one step below. The default is base 14 and
ratio 1.25; `paper` and `print` use a gentler 1.2, `brutalist` a louder 1.333.

```python
import svgwriter as svg

doc = svg.Document(360, 250)
doc.rect(0, 0, 360, 250).as_role("background")
for level, y in zip(range(1, 7), (42, 80, 110, 136, 157, 175)):
    doc.heading(f"Heading {level}", level=level, x=12, y=y)
doc.body("Body text at the base size", x=12, y=200)
doc.text("A quote, muted and italic", x=12, y=220).as_role("quote")
doc.text("A footnote", x=12, y=238).as_role("footnote")
```

Change the scale and every heading follows; a role entry still wins for one level:

```python
import svgwriter as svg

big = svg.themes.get("default").replace(fonts={"scale": {"base": 12, "ratio": 1.5}},
                                     roles={"heading.1": {"fill": "{palette.primary}"}})
doc = svg.Document(360, 140, theme=big)
doc.heading("Bold claim", level=1, x=12, y=62)
doc.heading("Supporting point", level=3, x=12, y=100)
doc.body("Details in body text.", x=12, y=126)
```

In a theme file:

```toml
[fonts.scale]
base = 15
ratio = 1.333

[roles.heading.2]   # one level of the scale, overridden
fill = "{palette.primary}"
```

Role names may have number segments (`heading.1`); the CSS class is `role-heading-1`. The
[Markdown and Word readers](export.md) mark headings, paragraphs, quotes, lists and links with these
roles, so an imported document restyles with `doc.theme = ...`.

## Role effects

A role can name an `effect`: any registered [effect](presets.md#effects), and so any filter preset. Every element
of the role gets it when the document is written, so switching `doc.theme` switches the effect too. Options follow
the name, and may be references (`"{palette.primary}"`) that resolve against the theme:

```python
import svgwriter as svg

bold = svg.themes.get("default").replace(roles={
    "title": {"effect": {"name": "long_shadow", "length": 4}},
    "badge": {"fill": "{palette.accent}", "effect": {"name": "glow", "radius": 3, "color": "{palette.accent}"}},
})
doc = svg.Document(260, 110, theme=bold)
doc.rect(0, 0, 260, 110).as_role("background")
doc.text("Results", x=20, y=44).as_role("title")      # still text: selectable, searchable
doc.circle(200, 70, 16).as_role("badge")
doc.theme = bold.replace(roles={"title": {"effect": "none"}})   # a variant without the shadow: it goes
```

A filter effect is built once per role and shared by its elements; its shadow color comes from the
`filter.shadow` role, so it follows the palette. Other effects (`neon`, `glass`, ...) style each element as
`el.effect.<name>(...)` would, sized to it. An element's own `filter` wins over a role's filter effect. Like any
filter, a role effect becomes a picture or is dropped in PowerPoint, Word and PDF (see
[pictures where an effect has no shape](diagrams-and-office.md#pictures-where-an-effect-has-no-shape)). `"effect": "none"` removes an effect in a variant; a role sets either `filter`
or `effect`, not both.

In a theme file, an effect is a name or an inline table:

```toml
[roles.title]
effect = {name = "long_shadow", length = 4}

[roles.badge]
effect = "glow"
```

Text keeps being text under a role effect: the filter applies to the `<text>` element, which stays editable
and searchable. A shared filter is written once per role (`<filter>` in `<defs>`, `filter="url(#...)"` on each
element) and is rebuilt from the theme on every write, so a document never carries a stale one. Notebook
output moves it to a class like any filter, and a [component](components.md) shown in a notebook reopens as
itself.

### Elevation

The `card`, `raised` and `overlay` roles float above the page at elevation levels 1, 2 and 3: a rounded panel
with a light outline under [`svg.filters.elevation`](presets.md#filters), a tight contact shade with a soft
shadow that drops and spreads with the level. They are the shadow tokens of a theme: a layout's `shadow=` names
one and its [box](layout.md#the-box-fill-stroke-radius-and-shadow) floats, in whatever look the theme gives
elevation; with a `fill` too, the fill wins the paint and the role adds the shadow.

```python
import svgwriter as svg

card = svg.VStack(
    svg.text("Storage").as_role("heading.4"),
    svg.text("42 GB of 64 GB used").as_role("caption"),
    gap=6, padding=16, shadow="card",
)
menu = svg.VStack(svg.text("Open"), svg.text("Save"), gap=6, padding=12, shadow="overlay")
doc = svg.Document(theme="default")
doc += svg.HStack(card, menu, gap=24, padding=16)
doc.theme = "brutalist"                                 # hard offset shadows instead
```

Each theme decides what elevation looks like: soft shadows on `default`, darker ones on the dark sides,
solid offset shadows on `mono`, `brutalist` and `sketch`, none on `print`. Change one level with
`replace(roles={"raised": {"effect": {"name": "elevation", "level": 2.5}}})`, or all three with a mapping
over `("card", "raised", "overlay")`.

## Hand-drawn roles: path effects

A role can name a `path_effect`: any registered [path effect](presets.md) (`roughen`, `dash`, `taper`, `stamp`, or
your own from `@svg.registry.path_effect`). When the document is written, every shape of the role (rectangles,
circles, lines, polygons, paths; not text or groups) is drawn as the `<path>` that `el.path_effect(name, ...)`
makes from it, so one theme can make a whole drawing look hand-drawn. The model keeps the original shapes;
switching `doc.theme` switches the look. The path keeps the shape's id, titles and animations. Options are those
of the path effect and may be lengths with units (`"1mm"`), which follow the page; shapes without a `seed`
option get one each, so equal shapes do not wobble alike.

```python
import svgwriter as svg

wobbly = svg.themes.get("default").replace(roles={
    "box": {"path_effect": {"name": "roughen", "segment": 8, "deviation": 1.5}},
    "line": {"path_effect": "roughen", "stroke-linecap": "round"},
})
doc = svg.Document(240, 100, theme=wobbly)
doc.rect(16, 16, 90, 60).as_role("box")
doc.rect(134, 16, 90, 60).as_role("box")
doc.line(106, 46, 134, 46).as_role("line")
```

```toml
[roles.box]
path-effect = {name = "roughen", deviation = 1.5}
```

The built-in `sketch` theme uses this: a paper-white ground, graphite outlines redrawn with a gentle wobble,
a handwriting font list (`'Segoe Print', 'Bradley Hand', 'Comic Neue', 'Comic Sans MS', 'Chalkboard SE',
cursive`) and a faint dashed grid.

```python
import svgwriter as svg

doc = svg.Document(420, 260, theme="sketch")
doc.rect(0, 0, 420, 260).as_role("background")
for x in range(20, 420, 40):
    doc.line(x, 0, x, 260).as_role("grid")
doc.text("Hand-drawn plan", x=24, y=40).as_role("title")
doc.rect(24, 64, 150, 80).as_role("box")
doc.text("Collect", x=60, y=110).as_role("text")
doc.line(176, 104, 254, 104).as_role("line")
doc.circle(300, 104, 44).as_role("shape")
doc.text("Ship", x=284, y=110).as_role("label")
doc.rect(24, 170, 90, 50).as_role("accent")
doc.polygon([(150, 220), (190, 170), (230, 220)]).as_role("success")
doc.circle(290, 196, 8).as_role("dot")
doc.text("a quick caption", x=260, y=240).as_role("caption")
```

`"path_effect": "none"` removes one in a variant; state roles cannot add one. Names and options are checked
when the theme is made: `roles.box.path-effect: unknown path effect 'roughn'; did you mean 'roughen'?`.

## Gradient and pattern roles

A role's `fill` or `stroke` may be a gradient or pattern instead of a color: a preset named with its options
(`{"gradient": "theme", "angle": 90}`, `{"pattern": "dots"}`) or, in Python, a paint element. The role's rule
reads `fill:url(#role-card-fill)`, and the paint is built from the document's theme into `<defs>` each time the
document is written:

```python
import svgwriter as svg

banner = svg.themes.get("default").dark.replace(roles={
    "banner": {"fill": {"gradient": "theme", "angle": 90}, "rx": "10"},
    "panel": {"fill": {"pattern": "dots", "gap": 10}, "stroke": "{palette.border}"},
})
doc = svg.Document(260, 120, theme=banner)
doc.rect(0, 0, 260, 120).as_role("background")
doc.rect(16, 16, 110, 88).as_role("banner")
doc.rect(140, 16, 104, 88).as_role("panel")
```

```toml
[roles.banner]
fill = {gradient = "theme", angle = 90}
```

Presets that leave colors to the theme work the same way outside roles: `svg.gradients.theme()`,
`svg.gradients.blend()`, `svg.gradients.mesh()`, `svg.filters.duotone()` and effects such as `neon`, `glass` or
`embossed_metal` remember that they read the theme, and a document with another palette rebuilds them from its own
when it is written. A gradient made outside any `with theme:` block is dark in a dark document:

```python
import svgwriter as svg

paint = svg.gradients.theme(angle=90)          # built with the default (light) palette
doc = svg.Document(200, 80, color_scheme="dark")
doc.rect(0, 0, 200, 80).as_role("background")
doc.rect(20, 16, 160, 48, rx=8, fill=paint)    # written with the dark primary and accent
```

## Nested roles and inheritance

Roles can be written nested. In a role's mapping, a key whose value is itself a mapping is a child role
(`man.head` below); every other key is style. `effect`, `path_effect` and a `fill` or `stroke` gradient or
pattern are style even though their values are mappings.

A dotted role inherits from each parent the theme has: `man.head` takes `man`'s style, then its own on top,
and `man.head.smile` takes both, so the nearest value wins at any depth. A parent written with only child
roles adds no role of its own. The dotted spelling (`"man.head": {...}`) means the same and inherits the same
way, and so do theme files (`[roles.man.head]`).

```python
import svgwriter as svg

people = svg.themes.get("default").replace(roles={
    "man": {
        "stroke": "{palette.foreground}", "stroke-width": 2, "fill": "none",
        "head": {"fill": "{palette.surface}", "smile": {"stroke": "{palette.error}", "fill": "none"}},
    },
})
doc = svg.Document(120, 120, theme=people)
doc.circle(60, 40, 24).as_role("man.head")
doc.path("M 48 46 Q 60 56 72 46").as_role("man.head.smile")
doc.line(60, 64, 60, 100).as_role("man")

found = people.resolve("man.head.smile")      # where each value comes from
print(found.chain)                            # ('man', 'man.head', 'man.head.smile')
print(dict(found.origins))                    # {'stroke': 'man.head.smile', 'stroke-width': 'man', 'fill': 'man.head.smile'}
```

Each role's rule in the output holds its whole merged style, so an element needs only its own class and
every renderer and exporter sees the same look. `theme.resolve(role)` gives the merged style, the role each
property came from and the chain of roles merged, for finding where a value is set. The effect a parent
names is inherited too; `"effect": "none"` on the child drops it. State roles (below) do not inherit: their
rules apply over the role's own rule.

## Role states

A role named `<role>.hover`, `<role>.active` or `<role>.focus` styles the elements of `<role>` in that state, as a
`.role-<role>:hover` rule (`:active`, `:focus`). Elements keep `as_role("button")`; the state rules come with it.
Viewers that are not interactive (images, PDF, video, office formats) show the resting state.

```python
import svgwriter as svg

ui = svg.themes.get("default").replace(roles={
    "button": {
        "fill": "{palette.primary}", "rx": "6",
        "hover": {"fill": "=lighten({palette.primary}, 0.1)"},
        "active": {"fill": "=darken({palette.primary}, 0.1)"},
    },
})
doc = svg.Document(200, 70, theme=ui)
doc.rect(20, 15, 160, 40).as_role("button")
doc.text("Hover me", x=100, y=40, text_anchor="middle").as_role("label")
```

```toml
[roles.button.hover]
fill = "=lighten({palette.primary}, 0.1)"
```

A state needs its role in the theme and cannot add an effect. `el.interact.hover(fill="{palette.accent}")`
also resolves references against the document theme.

## Motion

The `[motion]` table sets what `element.animate` presets use when the caller gives no `duration` or `ease`: `duration`
(seconds, default 1), `easing` (`linear`, `ease`, `ease-in`, `ease-out`, `ease-in-out`, `step-start`,
`step-end`; default `linear`) and `stagger`, the step of `animate.stagger(...)` (seconds, default 0.2). The theme
is the element's document theme, else a `with theme:` block's; values a preset is given win.

```python
import svgwriter as svg

snappy = svg.themes.get("default").replace(motion={"duration": 0.4, "easing": "ease-out", "stagger": 0.1})
doc = svg.Document(200, 60, theme=snappy)
row = doc.group(*(svg.circle(30 + 35 * i, 30, 12).as_role("dot") for i in range(5)))
row.animate.stagger("fade_in")                 # 0.4 s each, 0.1 s apart, easing out
print(snappy.motion["duration"], row.children[1].children[0].get("begin"))
```

```toml
[motion]
duration = 0.4
easing = "ease-out"
stagger = 0.1
```

## Built-in themes

Each built-in theme is a family with a light and a dark side; `color_scheme` picks the side (see
[Light and dark](#light-and-dark)). The side's `label` is the name docs and menus show.

| Theme | Light side | Dark side | Character | Signature effects |
| --- | --- | --- | --- | --- |
| `default` | Default | Default Dark | slate text, teal titles and shapes, amber dots; dark: light text on near-black, mint titles | soft layered elevation; dark: deep shadows, a soft glow on `accent` |
| `paper` | Paper | Noir | warm cream ground, brown ink, serif type; dark: warm off-white on charcoal, pale blue accent | warm, low shadows under square-ish cards; dark: a faint silver glow on `title` |
| `print` | Print | Default Dark | for papers: serif fonts, dark gray text, ink-blue emphasis, orange second color | none: flat, square panels that print cleanly |
| `mono` | Mono | Default Dark | black and white only, black borders | solid offset shadows |
| `brutalist` | Brutalist | Default Dark | yellow ground, black 2px borders, electric blue, heavy weights | big solid offset shadows on square panels |
| `dracula` | Alucard | Dracula | the Dracula palette | dark: a purple glow on `title`, a cyan one on `accent` |
| `one` | One Light | One Dark | the One palettes | dark: a cyan glow on `accent` |
| `sketch` | Sketch | Default Dark | hand-drawn: paper white, graphite outlines with a wobble, handwriting fonts, dashed grid | wobbly outlines on shapes and chart bars, pencil offset shadows |

`dracula` is dark as it is (its light side is Alucard); the others are light. Body and caption text on every
side meets WCAG AA contrast (4.5:1) against both `background` and `surface`; titles, which are large, meet 3:1.
`svg.themes.get(name)` returns one; `svg.themes.list()` lists them and `svg.themes.swatches()` shows them side by
side. Your own are in [Your own theme](#your-own-theme).

The built-in themes are TOML files in `svgwriter/model/theme/builtin/`, in the same format as your own
[theme files](#theme-files): `default.toml` declares every key, and the others `extend` it. The names
`light`, `dark`, `noir`, `alucard`, `one-light` and `one-dark` were themes of their own before the families;
asking for one says what it is now (`theme 'noir' is now theme='paper', color_scheme='dark'`).

The Dracula family follows the Dracula palette (MIT licensed, draculatheme.com) and the One family Atom's One
Dark and One Light themes (MIT licensed). Where an official comment gray is too faint for caption text, the
theme uses a lighter gray from the same palette.

Palette roles: `background`, `foreground`, `surface`, `border`, `muted`, `primary`, `on_primary` (ink on
`primary`), `secondary`, `accent`, `link`, `success`, `warning`, `error`, `shadow`. Unless a theme gives them, five
are [expressions](#expressions) or references to the others:

| Role | Default |
| --- | --- |
| `border` | `=mix({palette.foreground}, {palette.background}, 0.7)` |
| `muted` | `=mix({palette.foreground}, {palette.background}, 0.25)` |
| `shadow` | `=alpha({palette.foreground}, 0.2)` |
| `on_primary` | `=readable({palette.primary}, {palette.background}, {palette.foreground})` |
| `link` | `{palette.secondary}` |

The [theme key reference](../reference/theme-keys.md) lists every palette, dimension and motion key with its
default, kind and range.

## Variants

Themes are immutable. `replace` builds a variant: palette entries, font values and role properties merge
into the original. Palette entries can be functions of the palette and role values functions of the
theme, written with the typed `Color` methods (`lighten`, `darken`, `mix`, `with_alpha`), so derived values
follow their sources:

```python
import svgwriter as svg

brand = svg.themes.get("default").replace(
    name="brand",
    palette={"primary": "#7c3aed", "border": lambda p: p.primary.mix(p.background, 0.6)},
    fonts={"family": "Georgia, serif", "sizes": {"title": 28}},
    roles={
        "box": {"stroke-width": 2},                                  # merged into the existing box role
        "badge": lambda t: {"fill": t.palette.accent, "stroke": t.palette.primary},  # a new role
    },
)
print(brand.style("box"), brand.style("badge"))
tag = svg.Document(120, 50, theme=brand)
tag.rect(10, 10, 100, 30, rx=15).as_role("badge")
```

A role value may also be a reference, `"{palette.primary}"` or `"{fonts.sizes.title}"`, alone or inside
text (`"1px solid {palette.border}"`), or an expression starting with `=`. Unknown roles and references and reference cycles
raise `svg.errors.ThemeError` with the path of the value.

`theme.keys(prefix)` lists the keys of a theme as rows: what is written, what it works out to, where it comes
from (the theme that sets it, or the built-in file that declares it) and what it does. `theme.explain(key)`
follows one key through every key it uses:

```python
import svgwriter as svg

print(svg.themes.get("default").explain("palette.on_primary"))
for row in svg.themes.get("paper").keys("dimensions.code"):
    print(row.key, row.written, row.value, row.origin)
```

On the command line, `svgwriter theme keys paper --prefix dimensions` and
`svgwriter theme explain paper palette.muted --color-scheme dark` do the same.

## Light and dark

A theme holds both sides of a look. `color_scheme` on a document picks which one the output shows:

- `None` (the default): the theme as it is, `default` light and `dracula` dark.
- `"light"` or `"dark"`: that side everywhere, so `svg.Document(theme="paper", color_scheme="dark")` is Noir.
- `"auto"`: SVG and HTML follow the viewer's light or dark setting. The dark side's rules go under
  `@media (prefers-color-scheme: dark)`, so one file shows the right side in any browser; in notebooks the
  drawing follows the notebook's own theme in VS Code and JupyterLab. Formats with one look (PNG, PDF,
  PowerPoint, Word, ...) show the light side.

`theme.dark` and `theme.light` (or `theme.side("dark")`) are the sides as themes of their own: a theme that
already is that side is its own, and one with no dark side of its own borrows `default`'s. `dark=` gives your
theme one: a theme, a registered name (its dark side), or the changes (`label`, `palette`, `fonts`, `roles`,
`motion`) over the light side, which then follow the light side's own changes. Both sides share the theme's
[dimensions](#dimensions).

```python
import svgwriter as svg

duo = svg.themes.get("paper").replace(name="duo", dark={
    "label": "Duo Night",
    "palette": {"background": "#24201b", "foreground": "#efe6d8", "surface": "#2f2a23",
                "primary": "#e0a37a", "accent": "#d9b45a"},
})
pictures = []
for scheme in ("light", "dark"):
    doc = svg.Document(220, 110, theme=duo, color_scheme=scheme)
    doc.rect(0, 0, 220, 110).as_role("background")
    doc.rect(16, 16, 110, 78, rx=8).as_role("box")
    doc.circle(170, 55, 30).as_role("shape")
    doc.text(duo.side(scheme).label, x=30, y=60).as_role("title")
    pictures.append(doc)
print(duo.dark.label, duo.side("light").label)
```

Only role styles switch: presets built from theme colors (gradients, effects) and path effects come from the
light side, and Python code that reads `doc.theme.palette` gets the theme as it is; pass `theme.dark` to code
that wants the dark colors. In a theme file, `dark` (or `light`, for a dark theme) is a registered name or a
table, and `label` names a side:

```toml
name = "duo"
extends = "paper"

[dark]
label = "Duo Night"

[dark.palette]
background = "#24201b"
foreground = "#efe6d8"

[dark.roles.box]
stroke-width = 2
```

A file that starts from one side writes `extends = {theme = "default", color_scheme = "dark"}`.

## Dimensions

Sizes are theme keys too. The `[dimensions]` table holds four base tokens, `radius` (8), `padding` (12), `gap`
(8) and `line_height` (1.2), and the sizes of components worked out from them: a code block's `code.padding` is
`{dimensions.padding}` and its `code.radius` is `={dimensions.radius} - 2`, a callout's `callout.radius` follows
`radius`, a chart legend's gap is `={dimensions.gap} * 2`. A component parameter left at None takes the theme's
value (`svg.CodeBlock(..., padding=None)` is `code.padding`), and one you pass wins. Change a base token and
every size that follows it changes too:

```python
import svgwriter as svg

roomy = svg.themes.get("default").replace(name="roomy", dimensions={"radius": 14, "padding": "1em",
                                                                    "chart": {"bar": {"radius": 4}}})
print(roomy.dimension("code.radius"), roomy.dimensions["code.padding"])
print(roomy.explain("dimensions.code.radius"))
with roomy:
    snippet = svg.Document(240, 60)
    snippet += svg.CodeBlock("print('rounder')")
```

```toml
[dimensions]
radius = 14
padding = "1em"            # lengths take units: px, mm, pt, em (the text size)

[dimensions.chart.bar]
radius = 4
```

Every key has a kind (a length in user units, a plain number, a ratio from 0 to 1, an angle, a duration, a
choice of names, a list) and a range; a value of the wrong kind or out of range is an error naming the key.
Lengths written with units are converted (`em` against `fonts.sizes.text`), values may be `{dimensions.x}`
references and `=` expressions, and an unknown key suggests the closest ones. A dark side keeps its theme's
dimensions. `theme.dimensions` holds every value worked out, and the
[theme key reference](../reference/theme-keys.md) lists them all with what they do.

## Part of a drawing in another theme

`el.theme` and `el.color_scheme` draw one element and everything inside it in another theme, or in the other
side of the theme around it: a dark card on a light page, a light panel in a dark slide, the screen of a dark
phone. Both are also keywords of every element (`svg.group(..., color_scheme="dark")`).

```python
import svgwriter as svg

doc = svg.Document(420, 140)
doc.rect(0, 0, 420, 140).as_role("background")
day = doc.group(svg.rect(16, 16, 180, 108, rx=10).as_role("box"),
                svg.text("Day", x=32, y=56).as_role("title"), svg.text("plain text", x=32, y=96))
night = doc.group(svg.rect(224, 16, 180, 108, rx=10).as_role("box"),
                  svg.text("Night", x=240, y=56).as_role("title"), svg.text("plain text", x=240, y=96),
                  color_scheme="dark")
print(night.color_scheme, doc.theme.side("dark").label)
```

- **What changes:** the roles inside take the scope's theme. A role that theme lacks keeps the document theme's
  style, so your own roles still work. Content without a fill or stroke of its own draws in the scope's
  `foreground` instead of black (text, icons in `currentColor`, plain shapes), unless a fill reaches the scope
  from around it.
- **Nesting:** the nearest scope wins. Each scope takes what it does not set from around it: a group with
  `theme="paper"` inside a `color_scheme="dark"` group shows the dark side of `paper`, which is Noir.
- **Sides:** `color_scheme="dark"` shows [`theme.side("dark")`](#light-and-dark) of the theme in effect; `"auto"`
  (the default) follows what is around.
- **Asking:** `el.theme` and `el.color_scheme` are what an element sets itself; `el.shown_theme` is the side it is
  drawn in after every scope around it and the document (`night[1].shown_theme.label` is `'Default Dark'`), so
  your own drawing code can pick colors and fonts from the theme that will show them.
- **Effects:** role effects, path effects, role gradients and presets built from theme colors follow the scope
  too: a `card` in a dark scope gets the dark side's shadow, a `sketch` scope wobbles only its own shapes.

The SVG keeps the classes: elements in a scope also carry its class (`theme-default-dark`, from the side's label) and the sheet adds rules after
the document's own, such as `.theme-default-dark.theme-default-dark.role-box { ... }` (the class repeats so the rule outranks
every document-wide one). Notebook viewers that drop the sheet get the scope's values as attributes, images, PDF
and office formats draw it, and a saved file opens with the scope again. A scope whose theme is not registered
where the file is opened keeps the look it was saved with.

Measuring before the document is written uses the document theme, so text in a scope whose theme has other
fonts sizes to the document's fonts until layouts settle when it is written.


An expression starts with `=`, like a spreadsheet formula: `"=readable({palette.primary})"`,
`"={fonts.sizes.text} * 1.5"` (spaces after the `=` are fine). A text value without the `=` is never
evaluated: a color, a lone reference such as `"{palette.primary}"`, or CSS text with its references filled
in, so `"1px solid {palette.border}"`, `"12px/1.5 serif"` and `"-0.02em"` stay exactly as written.

Palette entries and role values can compute from other values this way, in Python and in theme files alike.
Derived values follow their sources: replacing `primary` changes everything computed from it.

```python
import svgwriter as svg

brand = svg.themes.get("default").replace(
    palette={
        "primary": "#7c3aed",
        "on_primary": "=readable({palette.primary})",
        "accent": "=mix({palette.primary}, {palette.background}, 0.4, 'oklch')",
    },
    roles={"badge": {
        "fill": "=lighten({palette.accent}, 0.2)",
        "font-size": "={fonts.sizes.text} * 1.5",
        "opacity": "=if(is_dark({palette.background}), 0.9, 0.7)",
    }},
)
print(brand.palette.on_primary.hex, brand.style("badge"))
tag = svg.Document(120, 50, theme=brand)
tag.rect(10, 10, 100, 30, rx=15, stroke="#7c3aed", stroke_width=2).as_role("badge")
```

| Kind | Forms |
| --- | --- |
| Colors | anything `svg.Color.from_string` reads: names (`navy`), hex (`#0f766e`), `rgb()`, `hsl()`, `hwb()`, `lab()`, `lch()`, `oklab()`, `oklch()`, `color()`, `device-cmyk()` |
| Numbers | `12`, `0.5`, `.5`, optionally with a unit (`2px`, `1mm`, `0.5em`, see [lengths](#lengths-with-units)); no exponents |
| Text | `'oklch'` or `"oklch"`, without escapes |
| Conditions | `true`, `false` |
| References | `{palette.primary}`, `{fonts.family}`, `{fonts.sizes.title}`, `{fonts.weights.bold}` |
| Arithmetic | `+`, `-`, `*`, `/` and unary `-` on numbers, with parentheses |
| Comparisons | `<`, `<=`, `>`, `>=` on numbers; `==`, `!=` on values of one kind; not chained |
| Logic | `and`, `or`, `not` on conditions |

| Function | Result |
| --- | --- |
| `lighten(c, amount)`, `darken(c, amount)` | `c` moved toward white or black in HSL; `amount` from 0 to 1 |
| `tint(c, amount)`, `shade(c, amount)` | `c` mixed with white or black in OKLab, keeping its hue; `amount` from 0 to 1 |
| `mix(a, b, weight?, space?, hue?)` | `a` blended toward `b` by `weight` (default 0.5) in a CSS `color-mix()` space: `'srgb'` (default), `'srgb-linear'`, `'display-p3'`, `'a98-rgb'`, `'rec2020'`, `'lab'`, `'oklab'`, `'xyz'`, `'xyz-d50'`, `'hsl'`, `'hwb'`, `'lch'` or `'oklch'`; `hue` is `'shorter'` (default), `'longer'`, `'increasing'` or `'decreasing'` |
| `alpha(c, a)` | `c` with opacity `a` |
| `opacity(c, t)` | `c` with its opacity multiplied by `t`, so a translucent color fades in proportion |
| `lightness(c, l)` | `c` at OKLCH lightness `l` (0 to 1), keeping chroma and hue: the same tone across hues |
| `rgb(r, g, b, a?)`, `hsl(h, s, l, a?)`, `oklch(l, c, h, a?)` | a color from computed channels, written with commas: `=rgb(255, 0, {dimensions.x})`; `r`, `g`, `b` from 0 to 255, `s`, `l` and alpha from 0 to 1, hues in degrees. Plain numbers only (`0.5`, not `50%`). CSS color text such as `rgb(255 0 0)` stays a literal |
| `saturate(c, amount)`, `desaturate(c, amount)` | HSL saturation raised or lowered |
| `hue_rotate(c, degrees)`, `complement(c)` | hue turned by `degrees`, or by 180 |
| `grayscale(c)`, `invert(c)` | gray of the same luminance; inverted channels |
| `luminance(c)` | WCAG relative luminance, 0 to 1 |
| `contrast(a, b)` | WCAG contrast ratio, 1 to 21 |
| `is_dark(c)`, `is_light(c)` | a condition |
| `readable(bg, a?, b?)` | of `a` and `b` (default black and white), the one with more contrast on `bg` |
| `min(x, ...)`, `max(x, ...)` | the smallest or largest number |
| `clamp(x, low, high)` | `x` kept within `low` and `high` |
| `round(x, digits?)` | `x` rounded to 0 (default) to 6 digits |
| `abs(x)` | `x` without its sign |
| `floor(x)`, `ceil(x)` | `x` rounded down or up to a whole number |
| `lerp(a, b, t)` | `a + (b - a) * t`, `t` from 0 to 1: the number twin of `mix` |
| `pow(x, n)` | `x` to the power `n`, plain numbers (`={fonts.sizes.text} * pow(1.2, 3)` for a modular scale) |
| `if(condition, then, else)` | `then` or `else`; only the chosen one is evaluated |

A palette entry must come out as a color; a role value as a color, number or text (a condition alone is
an error: choose with `if`). Saving a theme writes expressions back as given, `=` included.

```toml
[palette]
primary = "#38bdf8"
on_primary = "=readable({palette.primary})"
border = "=mix({palette.foreground}, {palette.background}, 0.6, 'oklab')"

[roles.badge]
fill = "{palette.primary}"
stroke = "=darken({palette.primary}, 0.3)"
stroke-width = "=max(1, {fonts.sizes.text} / 10)"
```

### Lengths with units

Role lengths may carry CSS units, written plainly (`"stroke-width": "0.5mm"`) or in expressions
(`"=1mm + 2pt"`, `"={fonts.sizes.text} * 0.1em"`). An expression computes in its first unit other than `px`:
other absolute units (`px`, `pt`, `pc`, `mm`, `cm`, `in`, `Q`) convert into it, plain numbers count in it, and
the result is CSS text such as `"1.7056mm"`. Relative units (`em`, `ex`, `%`) cannot mix with another unit.
When the document is written, absolute lengths become user units of the document: on a physically sized page
(`size="a4"`) they count in the page unit, as everywhere else, so `0.5mm` is half a millimeter on paper;
elsewhere they convert at 96 per inch. `px` and relative units stay as written.

```python
import svgwriter as svg

fine = svg.themes.get("print").replace(roles={"line": {"stroke-width": "=0.25mm * 2"}, "box": {"rx": "2mm"}})
page = svg.Document(size="a6-landscape", theme=fine)
page.rect(10, 10, 128, 85).as_role("box")
page.line(20, 52, 128, 52).as_role("line")
print(fine.style("line")["stroke-width"])
```

### Fonts

When a document is written, the font families its text roles use are checked against registered fonts
(`svg.registry.font`) and installed ones, once per family list. A family that looks like a typo of a known
font warns with the closest names (`font family 'Robotto' is not registered or installed; did you mean
'Roboto'?`), and so does a list where nothing is available and no generic family (`serif`, `sans-serif`,
`monospace`, `cursive`, `fantasy`) ends it. A registered family used by a theme is drawn with its own files in
PNG and embedded in PDF; for SVG, `doc.embed_fonts()` writes it into the file (see [Typography](text.md#typography)).

### Safety

Nothing in an expression, or anywhere in a theme file, runs Python. Expressions are read by a dedicated
tokenizer and parser and evaluated over a fixed table of the functions above, each mapped to one
`svg.Color` method or arithmetic helper; there is no `eval`, `exec` or `compile`, no attribute access,
no imports and no string formatting, and names in a file are never looked up as Python names. Text without
`=` is never evaluated at all. After `=`, anything outside the language is an error: names that are not
functions from the table (`=__import__('os')`, `=eval(...)`, `=a.b()`), unsupported operators (`**`, use
`pow(a, b)`; `%`)
and exponents (`9e999`). Limits keep evaluation small:

| Limit | Value |
| --- | --- |
| Expression length | 512 characters |
| Nesting of parentheses, calls and unary operators | 32 levels |
| Chain of palette references | 16 levels; cycles are errors |
| Size of any number, written or computed | 1,000,000 |
| Arguments of `min` and `max` | 16 |

Every error is a `ThemeError` that names the key, and the file when one was loaded, with a short reason:
`night.toml: palette.accent: lighten(): argument 2 must be between 0 and 1, got 5`.

## Errors and safety

Reading a theme file stops at its first problem. `svg.Theme.check(path)`, or `svgwriter theme check FILE` on
the command line, reports every problem at once, one line per key: invalid TOML, unknown keys with the closest
names, values of the wrong kind or out of range with the column of the expression, cycles, and the keys that
use a broken key (`palette.accent: uses palette.primary, which has an error`).

Role values are checked once they resolve, so theme files are safe to take from untrusted sources:

- A value that could leave its CSS declaration (braces, `;`, `<`, `>`, `@`, `\`, comments or unbalanced
  quotes) is an error rather than text written into the `<style>` sheet.
- Paints (`fill`, `stroke`, `stop-color`, `flood-color`, `lighting-color`, `color`) must parse as colors:
  names, hex, color functions, `none`, `currentColor` or `url(#id)`. References and expressions resolve
  first. `fill = "#ff"` fails with the role and property: `roles.box.fill: '#ff' is not a color`.
- Property names must be presentation properties (or `rx`, `ry`, `r`); a typo suggests the closest one,
  `roles.box.fil: unknown property 'fil'; did you mean 'fill' or 'filter'?`.
- `filter` takes CSS filter functions (`blur(2px)`, `drop-shadow(...)`) or `url(#id)`; filter presets go in
  the [`effect`](#role-effects) key. CSS motion (`transition`, `animation`) is rejected: animate with
  `element.animate` presets, whose defaults come from [`[motion]`](#motion), and style states with
  [state roles](#role-states).
- Effect, gradient and pattern names and their options are checked when the theme is made, with the closest
  names suggested: `roles.card.effect: unknown effect 'drop_shadw'; did you mean 'drop_shadow'?`,
  `effect 'drop_shadow' has no option 'blurr'; did you mean 'blur'?`.
- Unknown names suggest close ones: `theme.style("boxx")`, `extends = "drak"` and `el.as_role("boxx")`.
  `as_role` checks as soon as the theme is known (the element's document, or a `with theme:` block), else
  when the document is written, where the error names the element.
- `with` blocks must close innermost first; leaving an outer theme early is an error.
- Hover styles (`el.interact.hover(fill="{palette.accent}")`) resolve references against the document
  theme each time it is written.

## Using a theme

- `svg.Document(theme=...)` takes a `Theme` or a registered name; `doc.theme` reads or changes it.
- `with theme:` makes a theme the default for documents created in the block. It is a context variable,
  so threads and async tasks each keep their own; outside any block the default is `default`.
- `theme.style(role)` gives a role's resolved `Style`, for elements styled inline instead of by class;
  `theme.palette.primary` gives a single color.

```python
import svgwriter as svg

with svg.themes.get("print"):
    figure = svg.Document(200, 80)
    figure.rect(4, 4, 192, 72).as_role("box")
    figure.text("Figure 1", x=16, y=50).as_role("caption")
print(figure.theme.name, svg.Theme.current().name)
```

## Your own theme

`svg.registry.theme(theme)` registers a theme under its own name, and it then works everywhere a built-in
name does: `Document(theme="brand")`, `svg.themes.get("brand")`, `svg.themes.list()`.
`svg.registry.theme.unregister(name)` removes it again, and a taken name raises `ValueError` unless you pass
`replace=True`.

```python
brand = svg.themes.get("default").replace(name="brand", palette={"primary": "#ff6600"})
svg.registry.theme(brand)
doc = svg.Document(120, 60, theme="brand")
doc.rect(10, 10, 100, 40, rx=6).as_role("box")
print("brand" in svg.themes.list())
svg.registry.theme.unregister("brand")
```

A package ships themes through the `svgwriter.theme` entry-point group (see
[Write an extension](extending/packages.md)); a theme file in a project is picked up by the project itself
([Theme files](#theme-files)).

## Theme files

`theme.save(path)` writes TOML and `svg.Theme.open(path)` reads it. A file extends a registered theme
(`default` unless `extends` says otherwise) and holds only literals, references and
[expressions](#expressions); nothing in it runs.

```toml
name = "night"
extends = {theme = "default", color_scheme = "dark"}

[palette]
primary = "#38bdf8"
accent = "{palette.primary}"
on_primary = "=readable({palette.primary})"

[fonts.sizes]
title = 26

[roles.title]
fill = "{palette.primary}"

[roles."arrow.head"]
fill = "{palette.accent}"
```

A file may also hold a `label`, a [`[motion]`](#motion) and a [`[dimensions]`](#dimensions) table and a
[`dark`](#light-and-dark) entry, and roles may give
`effect`, `path-effect`, `fill` and `stroke` as inline tables (`fill = {gradient = "theme"}`); saving writes them back the same way (a paint given as a Python element
cannot be saved).

Values are text (colors, CSS, references or `=` expressions), numbers, or color arrays: `[r, g, b]` or
`[r, g, b, a]`, either all floats from 0 to 1 or all integers from 0 to 255 (a mix is an error). Font
sizes and weights are numbers. `fonts.family` and `fonts.monospace` are a family name or a list of font
files, relative to the theme file, loaded as an `svg.Typeface` (see [Typography](text.md#typography)).

`extends` may also name another theme file: a value ending in `.toml` is a path relative to the file
that holds it, so a dark variant repeats nothing it shares with the main theme. Files chain (a file can
extend a file that extends `paper`), and a cycle is an error naming every file in it. Only
`svg.Theme.open` reads such files, since `from_toml` has no folder to resolve against.

`extends` also takes a list, applied in order with later entries winning: `extends = ["paper", "roles.toml"]`
starts from `paper`, then lays `roles.toml` (a built-in theme name or a `.toml` path relative to the file)
over it. A listed file contributes only what it sets (and what it extends itself), so a file holding just
`[roles]` adds roles without resetting the palette. Chains and cycle errors work as above, and `save` writes
only what differs from the combined base.

```toml
# theme-dark.toml: everything else comes from theme.toml
name = "kit-dark"
extends = "theme.toml"

[palette]
background = "#111827"
text = "#f9fafb"
```

`save` writes what differs from the theme it `extends`: a variant made with `replace` on a registered theme
extends that theme, so `svg.themes.get("default").dark.replace(name="night").save(path)` writes two lines. References
and expressions are written as given, so they stay live; only values given as Python functions are written
as the colors and numbers they produce (a role given as a function is written as the properties it returns,
which a reader merges over the extended role). A theme read from a file remembers the file: saving it, or a
`replace` variant of it, edits that text, so comments, blank lines and key order stay, and only edited or
new keys change. A theme built directly with `svg.Theme(...)` is written in full.

```python
import svgwriter as svg

night = svg.Theme.from_toml("""
# Night, for slides
extends = {theme = "default", color_scheme = "dark"}

[palette]
primary = "#38bdf8"   # sky blue
""")
print(night.replace(palette={"accent": "{palette.primary}"}).to_toml())
```
