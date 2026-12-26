# Make your own theme

Change a built-in theme or write one from scratch: palette entries and role styles that compute from each other,
effects, hand-drawn outlines and paints for whole roles, hover states, motion defaults and sizes, saved as a
TOML file that a project or a package can share. Using themes, the built-in families and their light and dark
sides are in {doc}`themes`.

## Variants

Themes are immutable. `replace` builds a variant: palette entries, font values and role properties merge
into the original. Palette entries can be functions of the palette and role values functions of the
theme, written with the typed `Color` methods (`lighten`, `darken`, `mix`, `with_alpha`), so derived values
follow their sources:

```python
import vecscript as vs

brand = vs.themes.get("default").replace(
    name="brand",
    palette={"primary": "#7c3aed", "border": lambda p: p.primary.mix(p.background, 0.6)},
    fonts={"family": "Georgia, serif", "sizes": {"title": 28}},
    roles={
        "box": {"stroke-width": 2},                                  # merged into the existing box role
        "badge": lambda t: {"fill": t.palette.accent, "stroke": t.palette.primary},  # a new role
    },
)
print(brand.style("box"), brand.style("badge"))
tag = vs.Document(120, 50, theme=brand)
tag.rect(10, 10, 100, 30, rx=15).as_role("badge")
tag
```

A role value may also be a reference, `"{palette.primary}"` or `"{fonts.sizes.title}"`, alone or inside
text (`"1px solid {palette.border}"`), or an expression starting with `=`. Unknown roles and references and reference cycles
raise `vs.errors.ThemeError` with the path of the value.

`theme.keys(prefix)` lists the keys of a theme as rows: what is written, what it works out to, where it comes
from (the theme that sets it, or the built-in file that declares it) and what it does. `theme.explain(key)`
follows one key through every key it uses:

```python
import vecscript as vs

print(vs.themes.get("default").explain("palette.on_primary"))
for row in vs.themes.get("paper").keys("dimensions.code"):
    print(row.key, row.written, row.value, row.origin)
```

On the command line, `vecscript theme keys paper --prefix dimensions` and
`vecscript theme explain paper palette.muted --color-scheme dark` do the same. `theme.schema` holds the kind,
unit, range and note of every key, as the [theme key reference](../reference/theme-keys.md) shows them.

### From scratch

`vs.Theme(name, palette=..., fonts=..., roles=..., motion=..., dark=..., dimensions=..., label=...)` builds a
theme without starting from a variant. Whatever it leaves out comes from the standard keys: `border`, `muted`
and `shadow` derive from `foreground` and `background`, `on_primary` from `primary`, and every standard role
is there, so a palette of three colors is already a whole theme:

```python
import vecscript as vs

plain = vs.Theme("plain", palette={"background": "#fafafa", "foreground": "#111827", "primary": "#2563eb"})
print(plain.palette.border, plain.style("box"))
doc = vs.Document(160, 60, theme=plain)
doc.rect(0, 0, 160, 60).as_role("background")
card = doc.rect(10, 10, 60, 40, rx=6).as_role("box")
doc.text("Plain").as_role("title").right_of(card, gap=12)
doc
```

Prefer `replace` on a built-in theme when you want its look with a few changes: a variant saves as the few
lines it changes, while a theme built directly is [written in full](#theme-files).

## Palette groups

A palette can hold colors of its own next to the standard ones, and group a family of them. In a file, a
table under `[palette]` is a group: `[palette.tiger]` with `base`, `shade` and `light` gives the colors
`tiger.base`, `tiger.shade` and `tiger.light`. Groups nest (`[palette.tiger.eye]` gives `tiger.eye.base`).
The dotted name works wherever a palette name does: `palette["tiger.shade"]`, references and expressions
(`{palette.tiger.shade}`), and paint names: a role's `fill = "tiger.shade"`, a layout's box `stroke` or an
interaction's hover `fill`. A CSS color's own name wins, so a palette color named `red` is reached as
`{palette.red}`. Attributes walk the groups: `palette.tiger` is a `PaletteGroup`, a mapping of the group's colors by
the names inside it, so `palette.tiger.shade` is one color and a function can take the whole family.

```python
import vecscript as vs

cat = vs.Theme.from_toml("""
[palette.tiger]
base = "#ff9a2e"
shade = "=darken({palette.tiger}, 0.08)"
light = "#ffd8a8"

[roles.tiger]
fill = "tiger"
stroke = "tiger.shade"
stroke-width = 4
""")
tiger = cat.palette.tiger
print(cat.palette["tiger.light"], tiger.shade, list(tiger))
doc = vs.Document(160, 80, theme=cat)
face = doc.circle(40, 40, 30).as_role("tiger")
doc.circle(0, 0, 14, fill=tiger.light).right_of(face, gap=20)
doc
```

A group's own color is its `base`: `palette["tiger"]`, `{palette.tiger}` and the paint name `"tiger"` all give
`tiger.base`. TOML cannot hold both `tiger = "#ff9a2e"` and a `[palette.tiger]` table, and this way a color can
grow into a group without renaming anything that uses it. Keys and iteration give the full names
(`"tiger.base"`); flat names such as `tiger_shade` keep working as before.

In Python a group is a nested mapping, the same as the dotted names: `palette={"tiger": {"base": "#ff9a2e",
"shade": "#f07f1a"}}`. Variants merge groups key by key, so `replace(palette={"tiger": {"light": "#fff4e6"}})`
changes one color and keeps the rest; a color given for a group's name sets its `base`, and None for a group's
name takes the whole group back from the theme it extends (or drops it). Files that `extends` another and
`[dark.palette.tiger]` tables merge the same way, and `to_toml` writes groups back as `[palette.tiger]` tables.

## Expressions

An expression starts with `=`, like a spreadsheet formula: `"=readable({palette.primary})"`,
`"={fonts.sizes.text} * 1.5"` (spaces after the `=` are fine). A text value without the `=` is never
evaluated: a color, a lone reference such as `"{palette.primary}"`, or CSS text with its references filled
in, so `"1px solid {palette.border}"`, `"12px/1.5 serif"` and `"-0.02em"` stay exactly as written.

Palette entries and role values can compute from other values this way, in Python and in theme files alike.
Derived values follow their sources: replacing `primary` changes everything computed from it.

```python
import vecscript as vs

brand = vs.themes.get("default").replace(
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
tag = vs.Document(120, 50, theme=brand)
tag.rect(10, 10, 100, 30, rx=15, stroke="#7c3aed", stroke_width=2).as_role("badge")
tag
```

| Kind | Forms |
| --- | --- |
| Colors | anything `vs.Color.from_string` reads: names (`navy`), hex (`#0f766e`), `rgb()`, `hsl()`, `hwb()`, `lab()`, `lch()`, `oklab()`, `oklch()`, `color()`, `device-cmyk()` |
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
import vecscript as vs

fine = vs.themes.get("print").replace(roles={"line": {"stroke-width": "=0.25mm * 2"}, "box": {"rx": "2mm"}})
page = vs.Document(size="a6-landscape", theme=fine)
page.rect(10, 10, 128, 85).as_role("box")
page.line(20, 52, 128, 52).as_role("line")
print(fine.style("line")["stroke-width"])
page
```

### What expressions cannot do

Nothing in an expression, or anywhere in a theme file, runs Python. Expressions are read by a dedicated
tokenizer and parser and evaluated over a fixed table of the functions above, each mapped to one
`vs.Color` method or arithmetic helper; there is no `eval`, `exec` or `compile`, no attribute access,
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

## Dimensions

Sizes are theme keys too. The `[dimensions]` table holds four base tokens, `radius` (8), `padding` (12), `gap`
(8) and `line_height` (1.2), and the sizes of components worked out from them: a code block's `code.padding` is
`{dimensions.padding}` and its `code.radius` is `={dimensions.radius} - 2`, a callout's `callout.radius` follows
`radius`, a chart legend's gap is `={dimensions.gap} * 2`. A component parameter left at None takes the theme's
value (`vs.CodeBlock(..., padding=None)` is `code.padding`), and one you pass wins. Change a base token and
every size that follows it changes too:

```python
import vecscript as vs

roomy = vs.themes.get("default").replace(name="roomy", dimensions={"radius": 14, "padding": "1em",
                                                                    "chart": {"bar": {"radius": 4}}})
print(roomy.dimension("code.radius"), roomy.dimensions["code.padding"])
print(roomy.explain("dimensions.code.radius"))
snippet = vs.Document(theme=roomy)
rounder = snippet.add(vs.CodeBlock("print('rounder')"))
with vs.themes.get("default"):
    snippet.add(vs.CodeBlock("print('as before')")).below(rounder, gap=8, align="left")
snippet
```

The sizes come from the theme in effect for each element, by the one rule of
[Using a theme](themes.md#using-a-theme): an element looks like the nearest theme around it. So a document's theme
sizes everything in it: `vs.Document(theme=roomy)` draws exactly what a `with roomy:` block around building and
writing it would. What is closer wins over the document's theme: a `with theme:` block opened after the document
took its theme, for what is built inside it, and an element's own
[`theme`](themes.md#part-of-a-drawing-in-another-theme) for its subtree; either also gives them its colors and
fonts. Outside any document it is the innermost `with theme:` block, else `default`. The same theme gives the
palette colors that build-time choices read: a layout box's `stroke="primary"` and an effect's default color. A
component or box made before it joins a document is drawn again in the document's theme as it is added, and again
when `doc.theme` changes or it moves to another document; one whose drawing you edited by hand keeps it.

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

## Role effects

A role can name an `effect`: any registered [effect](presets.md#effects), and so any filter preset. Every element
of the role gets it when the document is written, so switching `doc.theme` switches the effect too. Options follow
the name, and may be references (`"{palette.primary}"`) that resolve against the theme:

```python
import vecscript as vs

bold = vs.themes.get("default").replace(roles={
    "title": {"effect": {"name": "long_shadow", "length": 4}},
    "badge": {"fill": "{palette.accent}", "effect": {"name": "glow", "radius": 3, "color": "{palette.accent}"}},
})
doc = vs.Document(260, 110, theme=bold, background=True)
doc.text("Results", x=20, y=44).as_role("title")      # still text: selectable, searchable
doc.circle(200, 70, 16).as_role("badge")
doc.theme = bold.replace(roles={"title": {"effect": "none"}})   # a variant without the shadow: it goes
doc
```

A filter effect is built once per role and shared by its elements; its shadow color comes from the
`filter.shadow` role, so it follows the palette. Other effects (`neon`, `glass`, ...) style each element as
`el.effect.<name>(...)` would, sized to it. An element's own `filter` wins over a role's filter effect. Like any
filter, a role effect becomes a picture or is dropped in PowerPoint, Word and PDF (see
[pictures where an effect has no shape](export.md#pictures-where-an-effect-has-no-shape)). `"effect": "none"` removes an effect in a variant; a role sets either `filter`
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

## Hand-drawn roles: path effects

A role can name a `path_effect`: any registered [path effect](presets.md) (`roughen`, `dash`, `taper`, `stamp`, or
your own from `@vs.registry.path_effect`). When the document is written, every shape of the role (rectangles,
circles, lines, polygons, paths; not text or groups) is drawn as the `<path>` that `el.path_effect(name, ...)`
makes from it, so one theme can make a whole drawing look hand-drawn. The model keeps the original shapes;
switching `doc.theme` switches the look. The path keeps the shape's id, titles and animations. Options are those
of the path effect and may be lengths with units (`"1mm"`), which follow the page; shapes without a `seed`
option get one each, so equal shapes do not wobble alike.

```python
import vecscript as vs

wobbly = vs.themes.get("default").replace(roles={
    "box": {"path_effect": {"name": "roughen", "segment": 8, "deviation": 1.5}},
    "line": {"path_effect": "roughen", "stroke-linecap": "round"},
})
doc = vs.Document(240, 100, theme=wobbly)
doc.rect(16, 16, 90, 60).as_role("box")
doc.rect(134, 16, 90, 60).as_role("box")
doc.line(106, 46, 134, 46).as_role("line")
doc
```

```toml
[roles.box]
path-effect = {name = "roughen", deviation = 1.5}
```

The built-in `sketch` theme uses this: a paper-white ground, graphite outlines redrawn with a gentle wobble,
a handwriting font list (`'Segoe Print', 'Bradley Hand', 'Comic Neue', 'Comic Sans MS', 'Chalkboard SE',
cursive`) and a faint dashed grid.

```python
import vecscript as vs

doc = vs.Document(420, 260, theme="sketch", background=True)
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
doc
```

`"path_effect": "none"` removes one in a variant; state roles cannot add one. Names and options are checked
when the theme is made: `roles.box.path-effect: unknown path effect 'roughn'; did you mean 'roughen'?`.

## Gradient and pattern roles

A role's `fill` or `stroke` may be a gradient or pattern instead of a color: a preset named with its options
(`{"gradient": "theme", "angle": 90}`, `{"pattern": "dots"}`) or, in Python, a paint element. The role's rule
reads `fill:url(#role-card-fill)`, and the paint is built from the document's theme into `<defs>` each time the
document is written:

```python
import vecscript as vs

banner = vs.themes.get("default").dark.replace(roles={
    "banner": {"fill": {"gradient": "theme", "angle": 90}, "rx": "10"},
    "panel": {"fill": {"pattern": "dots", "gap": 10}, "stroke": "{palette.border}"},
})
doc = vs.Document(260, 120, theme=banner, background=True)
doc.rect(16, 16, 110, 88).as_role("banner")
doc.rect(140, 16, 104, 88).as_role("panel")
doc
```

```toml
[roles.banner]
fill = {gradient = "theme", angle = 90}
```

Presets that leave colors to the theme work the same way outside roles: `vs.gradients.theme()`,
`vs.gradients.blend()`, `vs.gradients.mesh()`, `vs.filters.duotone()` and effects such as `neon`, `glass` or
`embossed_metal` remember that they read the theme, and a document with another palette rebuilds them from its own
when it is written. A gradient made outside any `with theme:` block is dark in a dark document:

```python
import vecscript as vs

paint = vs.gradients.theme(angle=90)          # built with the default (light) palette
doc = vs.Document(200, 80, color_scheme="dark", background=True)
doc.rect(20, 16, 160, 48, rx=8, fill=paint)    # written with the dark primary and accent
doc
```

## Nested roles and inheritance

Roles can be written nested. In a role's mapping, a key whose value is itself a mapping is a child role
(`man.head` below); every other key is style. `effect`, `path_effect` and a `fill` or `stroke` gradient or
pattern are style even though their values are mappings.

Five keys are reserved for that reason and cannot name a child role: `effect`, `path-effect` (also spelled
`path_effect`), `fill` and `stroke`. A table under one of them holds that key's options, so it must name what
it is: `name` for an effect or a path effect, `gradient` or `pattern` for a paint. A table that names neither
reads like a child role, and the error says so: `roles.box.fill: this table has no gradient or pattern key, so
it looks like a child role; ...`. Give such a child another name (`box.fill_area`).

A dotted role inherits from each parent the theme has: `man.head` takes `man`'s style, then its own on top,
and `man.head.smile` takes both, so the nearest value wins at any depth. A parent written with only child
roles adds no role of its own. The dotted spelling (`"man.head": {...}`) means the same and inherits the same
way, and so do theme files (`[roles.man.head]`).

```python
import vecscript as vs

people = vs.themes.get("default").replace(roles={
    "man": {
        "stroke": "{palette.foreground}", "stroke-width": 2, "fill": "none",
        "head": {"fill": "{palette.surface}", "smile": {"stroke": "{palette.error}", "fill": "none"}},
    },
})
doc = vs.Document(120, 120, theme=people)
doc.circle(60, 40, 24).as_role("man.head")
doc.path("M 48 46 Q 60 56 72 46").as_role("man.head.smile")
doc.line(60, 64, 60, 100).as_role("man")

found = people.resolve("man.head.smile")      # where each value comes from
print(found.chain)                            # ('man', 'man.head', 'man.head.smile')
print(dict(found.origins))                    # {'stroke': 'man.head.smile', 'stroke-width': 'man', 'fill': 'man.head.smile'}
doc
```

Each role's rule in the output holds its whole merged style, so an element needs only its own class and
every renderer and exporter sees the same look. `theme.resolve(role)` gives the merged style, the role each
property came from and the chain of roles merged, for finding where a value is set. The effect a parent
names is inherited too; `"effect": "none"` on the child drops it. State roles (below) do not inherit: their
rules apply over the role's own rule.

### Roles in code

`theme.roles` holds every role, and dots walk the nested names the way they walk
[palette groups](#palette-groups): `people.roles.man.head` is the role `man.head`, as is
`people.roles["man.head"]`. A role reads its look in that theme, inherited values included: `fill`, `stroke`,
`style`, `effect`, `path_effect` and `attributes`, with `source` for what the theme gives it as written and
`name` for its dotted name. A name that is not a Python word, such as `chart.series.1`, reads by key.

`as_role` takes a role as it takes its name, and so does every parameter that takes a role name: a layout's
`fill`, `stroke` and `shadow`, `Document(background=)`, the `role=` of markers, patterns, filters and
`vs.ops.text_width`, and the theme's own `style`, `resolve` and `to_css`. A role stands for its name, so the
element follows the theme in effect where it is drawn, whichever theme the role was read from: a role read from
`paper` marks a card that a `default` document draws in `default`'s look, and the look changes with
`doc.theme`. A theme that lacks the role raises, as for the name.

A name the theme lacks raises with the closest names: `people.roles.man.haed` raises an `AttributeError`
that suggests `man.head`. A parent written with only child roles,
like `chart` of the standard roles, leads to its roles but has no look of its own.

```python
import vecscript as vs

people = vs.themes.get("default").replace(roles={
    "man": {"stroke": "{palette.foreground}", "stroke-width": 2, "fill": "none",
            "head": {"fill": "{palette.surface}"}},
})
head = people.roles.man.head
print(head.name, head.fill, head.stroke)      # man.head #f4f6f8 #1f2933
doc = vs.Document(160, 80, theme=people)
face = doc.circle(40, 40, 24).as_role(head)
note = doc.add(vs.VStack(vs.text("Hi").as_role(people.roles.caption), padding=6,
                          fill=people.roles.surface, stroke=people.roles.man))
note.right_of(face, gap=12)
doc
```

## Role states

A role named `<role>.hover`, `<role>.active` or `<role>.focus` styles the elements of `<role>` in that state, as a
`.role-<role>:hover` rule (`:active`, `:focus`). Elements keep `as_role("button")`; the state rules come with it.
Viewers that are not interactive (images, PDF, video, office formats) show the resting state.

```python
import vecscript as vs

ui = vs.themes.get("default").replace(roles={
    "button": {
        "fill": "{palette.primary}", "rx": "6",
        "hover": {"fill": "=lighten({palette.primary}, 0.1)"},
        "active": {"fill": "=darken({palette.primary}, 0.1)"},
    },
})
doc = vs.Document(200, 70, theme=ui)
doc.rect(20, 15, 160, 40).as_role("button")
doc.text("Hover me", x=100, y=40, text_anchor="middle").as_role("label")
doc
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
is the one in effect for the element, as for [dimensions](#dimensions); values a preset is given win.

```python
import vecscript as vs

snappy = vs.themes.get("default").replace(motion={"duration": 0.4, "easing": "ease-out", "stagger": 0.1})
doc = vs.Document(200, 60, theme=snappy)
row = doc.group(*(vs.circle(30 + 35 * i, 30, 12).as_role("dot") for i in range(5)))
row.animate.stagger("fade_in")                 # 0.4 s each, 0.1 s apart, easing out
print(snappy.motion["duration"], row[1].find_all(vs.Animate)[0].get("begin"))
doc
```

```toml
[motion]
duration = 0.4
easing = "ease-out"
stagger = 0.1
```

## Your own theme

`vs.registry.theme(theme)` registers a theme under its own name, and it then works everywhere a built-in
name does: `Document(theme="brand")`, `vs.themes.get("brand")`, `vs.themes.list()`.
`vs.registry.theme.unregister(name)` removes it again, and a taken name raises `ValueError` unless you pass
`replace=True`.

```python
brand = vs.themes.get("default").replace(name="brand", palette={"primary": "#ff6600"})
vs.registry.theme(brand)
doc = vs.Document(120, 60, theme="brand")
doc.rect(10, 10, 100, 40, rx=6).as_role("box")
print("brand" in vs.themes.list())
vs.registry.theme.unregister("brand")
doc
```

A package ships themes through the `vecscript.theme` entry-point group (see
[Write an extension](extending/packages.md)); a theme file in a project is picked up by the project itself
([Theme files](#theme-files)).

## Theme files

`theme.save(path)` writes TOML and `vs.Theme.open(path)` reads it. A file extends a registered theme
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

A file may also hold a `label`, a [`[motion]`](#motion) and a [`[dimensions]`](#dimensions) table, a
[`dark`](themes.md#light-and-dark) entry, [palette groups](#palette-groups) and
[tables of your own](#tables-of-your-own), and roles may give `effect`, `path-effect`, `fill` and `stroke` as
inline tables (`fill = {gradient = "theme"}`); saving writes them back the same way (a paint given as a Python
element cannot be saved).

Values are text (colors, CSS, references or `=` expressions), numbers, or color arrays: `[r, g, b]` or
`[r, g, b, a]`, either all floats from 0 to 1 or all integers from 0 to 255 (a mix is an error). Font
sizes and weights are numbers. `fonts.family` and `fonts.monospace` are a family name or a list of font
files, relative to the theme file, loaded as an `vs.Typeface` (see [Typography](text.md#typography)).

`extends` may also name another theme file: a value ending in `.toml` is a path relative to the file
that holds it, so a dark variant repeats nothing it shares with the main theme. Files chain (a file can
extend a file that extends `paper`), and a cycle is an error naming every file in it. Only
`vs.Theme.open` reads such files, since `from_toml` has no folder to resolve against.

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
extends that theme, so `vs.themes.get("default").dark.replace(name="night").save(path)` writes two lines. References
and expressions are written as given, so they stay live; only values given as Python functions are written
as the colors and numbers they produce (a role given as a function is written as the properties it returns,
which a reader merges over the extended role). A theme read from a file remembers the file: saving it, or a
`replace` variant of it, edits that text, so comments, blank lines and key order stay, and only edited or
new keys change. A theme built directly with `vs.Theme(...)` is written in full.

```python
import vecscript as vs

night = vs.Theme.from_toml("""
# Night, for slides
extends = {theme = "default", color_scheme = "dark"}

[palette]
primary = "#38bdf8"   # sky blue
""")
print(night.replace(palette={"accent": "{palette.primary}"}).to_toml())
```

## Tables of your own

A theme file is a nested table, and it can carry tables the theme does not know: the page size of a project, a
brand's names, the settings of your own components. Any table besides `[palette]`, `[fonts]`, `[roles]`,
`[motion]`, `[dimensions]`, `[dark]` and `[light]`, and any top-level key besides `name`, `label` and
`extends`, is kept as data of your own in `theme.data`. Keys are dotted as references write them, and
attributes walk the tables, so `[frame] size = "20in"` reads as `theme.data.frame.size` or
`theme.data["frame.size"]`; `theme.data.frame` is the view of that one table. Keeping them on `theme.data`
keeps them apart from the theme's own names: a table called `palette`, `keys` or `replace` cannot happen.

Values are text, numbers, `true` or `false`, and lists of them. Text that is a number with a length unit
(`"20in"`, `"4mm"`, `"1.5em"`) gives an `vs.Length`, usable wherever a length is. References fill in and `=`
expressions are worked out as in the rest of the file, and roles, dimensions and expressions reference your
keys by their names, `{frame.size}`, a length counting as its user units. Palette colors can use them too, so a
brand's colors can be worked out from one number (`primary = "=oklch(0.55, 0.15, {brand.hue})"`) and
`replace(data={"brand": {"hue": 20}})` turns every one of them; a key a palette color uses cannot itself use the
palette:

```python
import vecscript as vs

poster = vs.Theme.from_toml("""
[frame]
width = "4in"
height = "={frame.width} / 2"
title = "Spring sale"

[roles.headline]
font-size = "={frame.width} / 12"
fill = "{palette.primary}"
""")
frame = poster.data.frame
print(repr(frame.width), frame.height, poster.style("headline")["font-size"])
doc = vs.Document(frame.width.to_user_units(), frame.height, theme=poster)
doc.rect(0, 0, doc.width, doc.height).as_role("box")
doc.text(frame.title, x=24, y=60).as_role("headline")
doc
```

`replace(data={"frame": {"width": "6in"}})` changes keys of a variant, flat or nested, None unsetting a key or a
whole table; files that `extends` another merge them key by key, both sides of a theme share them (a `[dark]`
table holds no tables of your own), and `to_toml` writes them back. `theme.keys()` and `theme.explain(key)`
list them too. A table named close to a known one, such as `[pallete]`, `[role]` or `[dimension]`, is most
likely a typo, so reading it warns with the name it looks like (`[pallete] is read as a table of your own;
did you mean 'palette'?`), and `vs.Theme.check` reports it.

## Font families are checked

When a document is written, the font families its text roles use are checked against registered fonts
(`vs.registry.font`) and installed ones, once per family list. A family that looks like a typo of a known
font warns with the closest names (`font family 'Robotto' is not registered or installed; did you mean
'Roboto'?`), and so does a list where nothing is available and no generic family (`serif`, `sans-serif`,
`monospace`, `cursive`, `fantasy`) ends it. A registered family used by a theme is drawn with its own files in
PNG and embedded in PDF; for SVG, `doc.embed_fonts()` writes it into the file (see [Typography](text.md#typography)).

## Errors and safety

Reading a theme file stops at its first problem. `vs.Theme.check(path)`, or `vecscript theme check FILE` on
the command line, reports every problem at once, one line per key: invalid TOML, unknown keys of a known table
and tables of your own named like a known one, with the closest names, values of the wrong kind or out of range
with the column of the expression, cycles, and the keys that use a broken key:

```python
import vecscript as vs

with open("bad.toml", "w", encoding="utf-8") as file:
    file.write('name = "bad"\n[palette]\nprimary = "#ff"\naccent = "=lighten({palette.primary}, 0.2)"\n'
               '[roles.box]\nfil = "red"\n')
for problem in vs.Theme.check("bad.toml"):
    print(problem)
```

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
