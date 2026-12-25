# Themes

A theme is a palette, fonts and the styles of named *roles*. Elements say what they are
(`as_role("box")`, `as_role("title")`) rather than which colors they use, and the document's theme
decides how each role looks. Changing the theme restyles the whole drawing. This page uses the built-in themes;
{doc}`custom-themes` changes them and writes your own.

```python
import svgwriter as svg

doc = svg.Document(240, 100, color_scheme="dark", background=True)
doc.text("Results", x=16, y=34).as_role("title")
doc.rect(16, 50, 90, 34, rx=6).as_role("box")
doc += svg.paths.star(200, 60, 20, 8)          # builder shapes carry roles already
doc += svg.paths.arrow(110, 67, 160, 67)

dark = doc.snapshot(0)                                  # a still of the dark one, to compare
doc.theme = "paper"                               # restyle everything
print(doc.theme.name, doc.theme.style("title"))
svg.show(doc, dark)
```

## Using a theme

- `svg.Document(theme=...)` takes a `Theme` or a registered name; `doc.theme` reads or changes it. The theme
  styles everything in the document, sizes and fonts of components and layouts included, just as a `with theme:`
  block around building and writing it would.
- `with theme:` makes a theme the default for documents created in the block and for elements outside any
  document. A block opened inside a document's life is a [scope](#part-of-a-drawing-in-another-theme) for what is
  built in it: its colors, fonts and [sizes](custom-themes.md#dimensions). It is a context variable, so threads
  and async tasks each keep their own; outside any block the default is `default`.
- One rule decides which theme draws an element: **an element looks like the nearest theme around it.** Nearest
  first, that is its own `el.theme` or one an ancestor sets, a `with theme:` block it was built in, the document's
  theme, and outside any document the innermost `with theme:` block.
- Plain content follows that theme too. Text without a fill draws in the theme's text color (its `lettering`
  role, `foreground` unless a theme sets it) and text without a family in its `fonts.family`, measured that way
  as well; lines, polylines and open paths without a stroke draw in its `ink` role. A value of the element's own,
  inherited from a group or given by a role wins.
- `color_scheme="dark"` (or `"light"`, `"auto"`) picks a side of the theme; `svg.themes.get("paper").dark` is
  that side as a theme of its own (Noir). See [Light and dark](#light-and-dark).
- `theme.roles.card` gives a role, whose look reads in code (`fill`, `stroke`, `style`), and which `as_role`
  takes as it takes the name; dots walk [nested roles](custom-themes.md#roles-in-code) (`theme.roles.chart.axis`).
  `theme.style(role)` gives a role's resolved `Style`, for elements styled inline instead of by class;
  `theme.palette.primary` gives a single color (`theme.palette.tiger.shade` one of a
  [group](custom-themes.md#palette-groups)), and `theme.is_dark` says whether its background is dark.
- `theme.data` holds the [tables of your own](custom-themes.md#tables-of-your-own) a theme file carries, such
  as `theme.data.frame.size` for a `[frame]` table.
- `svg.Theme.of(x)` turns a `Theme`, a registered name or None (the current theme) into a theme, for
  functions of your own that take any of them.

```python
import svgwriter as svg

with svg.themes.get("print"):
    figure = svg.Document(200, 80)
    figure.rect(4, 4, 192, 72).as_role("box")
    figure.text("Figure 1", x=16, y=50).as_role("caption")
print(figure.theme.name, svg.Theme.current().name)
figure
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
side. Your own are in [Your own theme](custom-themes.md#your-own-theme).

The built-in themes are TOML files in `svgwriter/model/theme/builtin/`, in the same format as your own
[theme files](custom-themes.md#theme-files): `default.toml` declares every key, and the others `extend` it. The names
`light`, `dark`, `noir`, `alucard`, `one-light` and `one-dark` were themes of their own before the families;
asking for one raises an error that says what it is now (`theme 'noir' is now theme='paper', color_scheme='dark'`).

The Dracula family follows the Dracula palette (MIT licensed, draculatheme.com) and the One family Atom's One
Dark and One Light themes (MIT licensed). Where an official comment gray is too faint for caption text, the
theme uses a lighter gray from the same palette.

Palette roles: `background`, `foreground`, `surface`, `border`, `muted`, `primary`, `on_primary` (ink on
`primary`), `secondary`, `accent`, `link`, `success`, `warning`, `error`, `shadow`. Unless a theme gives them, five
are [expressions](custom-themes.md#expressions) or references to the others:

| Role | Default |
| --- | --- |
| `border` | `=mix({palette.foreground}, {palette.background}, 0.7)` |
| `muted` | `=mix({palette.foreground}, {palette.background}, 0.25)` |
| `shadow` | `=alpha({palette.foreground}, 0.2)` |
| `on_primary` | `=readable({palette.primary}, {palette.background}, {palette.foreground})` |
| `link` | `{palette.secondary}` |

A theme can add colors of its own, and group them: `[palette.tiger]` with `base`, `shade` and `light` gives
`tiger.shade` and the rest (see [Palette groups](custom-themes.md#palette-groups)). The
[theme key reference](../reference/theme-keys.md) lists every palette, dimension and motion key with its
default, kind and range.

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
[dimensions](custom-themes.md#dimensions).

```python
import svgwriter as svg

duo = svg.themes.get("paper").replace(name="duo", dark={
    "label": "Duo Night",
    "palette": {"background": "#24201b", "foreground": "#efe6d8", "surface": "#2f2a23",
                "primary": "#e0a37a", "accent": "#d9b45a"},
})
pictures = []
for scheme in ("light", "dark"):
    doc = svg.Document(220, 110, theme=duo, color_scheme=scheme, background=True)
    doc.rect(16, 16, 110, 78, rx=8).as_role("box")
    doc.circle(170, 55, 30).as_role("shape")
    doc.text(duo.side(scheme).label, x=30, y=60).as_role("title")
    pictures.append(doc)
print(duo.dark.label, duo.side("light").label)
svg.show(*pictures)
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

## Part of a drawing in another theme

`el.theme` and `el.color_scheme` draw one element and everything inside it in another theme, or in the other
side of the theme around it: a dark card on a light page, a light panel in a dark slide, the screen of a dark
phone. Both are also keywords of every element (`svg.group(..., color_scheme="dark")`).

```python
import svgwriter as svg

doc = svg.Document(420, 140, background=True)
day = doc.group(svg.rect(16, 16, 180, 108, rx=10).as_role("box"),
                svg.text("Day", x=32, y=56).as_role("title"), svg.text("plain text", x=32, y=96))
night = doc.group(svg.rect(224, 16, 180, 108, rx=10).as_role("box"),
                  svg.text("Night", x=240, y=56).as_role("title"), svg.text("plain text", x=240, y=96),
                  color_scheme="dark")
print(night.color_scheme, doc.theme.side("dark").label)
doc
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
- **With blocks:** a `with theme:` block opened inside a document's life is a scope for what is built in it,
  the same as setting `el.theme` on each of those elements. The block's elements keep `el.theme` at None; the
  scope is written with the file, so it opens as `el.theme` set. Setting `doc.theme` after the blocks overrides
  them: it counts as newer, so their elements take the document's new theme.

```python
import svgwriter as svg

doc = svg.Document(theme="paper")
day = doc.add(svg.VStack(svg.text("Paper").as_role("title"), padding=12, fill="surface", stroke="primary"))
with svg.themes.get("dracula"):
    night = doc.add(svg.VStack(svg.text("Dracula").as_role("title"), padding=12, fill="surface", stroke="primary"))
night.right_of(day, gap=12)
print(night.theme, night.shown_theme.label)
doc
```

The SVG keeps the classes: elements in a scope also carry its class (`theme-default-dark`, from the side's label) and the sheet adds rules after
the document's own, such as `.theme-default-dark.theme-default-dark.role-box { ... }` (the class repeats so the rule outranks
every document-wide one). Notebook viewers that drop the sheet get the scope's values as attributes, images, PDF
and office formats draw it, and a saved file opens with the scope again. A scope whose theme is not registered
where the file is opened keeps the look it was saved with.

Measuring before the document is written uses the document theme, so text in a scope whose theme has other
fonts sizes to the document's fonts until layouts settle when it is written.

## Roles in the output

The SVG gets one `<style id="svgwriter-theme">` holding a `.role-<name>` rule for each role in use
(`arrow.head` becomes `.role-arrow-head`), and elements get the matching class. Nothing else changes, so
the file stays portable: browsers, editors and every svgwriter renderer and exporter (PNG, PDF, EPS,
PowerPoint, ...) resolve the sheet. A themed file read back with `Document.open` keeps its sheet; setting
`doc.theme` replaces the rules on output. `theme.to_css()` is that sheet on its own (for a web page that
styles inline SVG), `svg.Theme.class_name("arrow.head")` the class (`role-arrow-head`) and
`svg.Theme.selector("button.hover")` a rule's selector (`.role-button:hover`).

Opening a file finds the theme that wrote its sheet. A file with components also names it on the sheet
(`svgwriter:sheet-theme="paper"`), so a registered theme is found by its name, one that differs from another only
in its sizes included. Otherwise the theme in effect where the file opens, then the first registered theme, whose
sheet is the same; a theme found nowhere comes back as the sheet's role styles over the theme in effect.

Corner radii and radius (`rx`, `ry`, `r`) are geometry, which SVG 1.1 style sheets cannot set, so a role
that gives them writes them as attributes on its elements instead (an `rx` set on the element wins):
`theme.replace(roles={"card": {"rx": 4}})` rounds every card less. `theme.attributes(role)` lists what a
role writes that way, and `theme.effect(role)` the [effect](custom-themes.md#role-effects) it applies.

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
warn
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
| `graph.node`, `graph.edge`, `graph.arrow`, `graph.label`, `graph.edge.label` | the nodes, edges, arrowheads and labels of [drawn graphs](diagrams.md#graphs) |
| `geo.area`, `geo.line`, `geo.point` | the polygons, line strings and points of [drawn geometries](python-objects.md#maps-and-geometry) |

## Elevation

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
doc
```

Each theme decides what elevation looks like: soft shadows on `default`, darker ones on the dark sides,
solid offset shadows on `mono`, `brutalist` and `sketch`, none on `print`. Change one level with
`replace(roles={"raised": {"effect": {"name": "elevation", "level": 2.5}}})`, or all three with a mapping
over `("card", "raised", "overlay")`.

## Type scale

`[fonts.scale]` sets the size of body text (`base`) and the factor between heading levels (`ratio`).
`heading.5` and `body` are `base`, each level up multiplies by `ratio` (`heading.1` is
`base * ratio**4`), and `heading.6` and `footnote` are one step below. The default is base 14 and
ratio 1.25; `paper` and `print` use a gentler 1.2, `brutalist` a louder 1.333.

```python
import svgwriter as svg

doc = svg.Document(360, 250, background=True)
for level, y in zip(range(1, 7), (42, 80, 110, 136, 157, 175)):
    doc.heading(f"Heading {level}", level=level, x=12, y=y)
doc.body("Body text at the base size", x=12, y=200)
doc.text("A quote, muted and italic", x=12, y=220).as_role("quote")
doc.text("A footnote", x=12, y=238).as_role("footnote")
doc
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
doc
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

## When a theme complains

| Message | Fix |
| --- | --- |
| `UnknownNameError: unknown theme 'drakula'; did you mean 'dracula'?` | a name from `svg.themes.list()`, or register your theme ([Your own theme](custom-themes.md#your-own-theme)) |
| `UnknownNameError: theme 'noir' is now theme='paper', color_scheme='dark'` | the old single-side names are sides of a family now; use what the message says |
| `ValueError: color_scheme must be one of 'auto', 'light', 'dark', got 'night'; ...` | one of the three, or None |
| `ThemeError: as_role('boxx'): theme 'default' has no role 'boxx'; did you mean 'box'?` | a [standard role](#standard-roles), or add the role to your theme |
| `AttributeError: unknown palette role 'primaryy'; did you mean 'primary'?` | the palette roles are listed [above](#built-in-themes); your own colors and [groups](custom-themes.md#palette-groups) are in the theme's file |

Errors in themes you write, and in theme files, are in [Make your own theme](custom-themes.md#errors-and-safety).
The [theme reference](../reference/theme.md) lists `Theme` and the catalog.
