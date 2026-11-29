# Filters

Ready-made filters and the animated effects that keep text as text are in the [Presets guide](presets.md).

A filter is a small graph of `fe*` primitives. Each primitive reads an input (`in_=`, and `in2=` for
the two-input ones) and produces a result. Pass the primitive itself as an input and svgwriter names
the results for you; keywords such as `"SourceAlpha"` and `"SourceGraphic"` work too.

```python
import svgwriter as svg

blur = svg.FeGaussianBlur(3, in_="SourceAlpha")
shadow = svg.FeOffset(2, 2, in_=blur)
drop = svg.Filter(svg.FeMerge(shadow, "SourceGraphic"))   # blur and offset come along
print([p.tag for p in drop.primitives])

doc = svg.Document(80, 60)
doc.rect(10, 10, 50, 30, fill="gold", filter=drop)       # the filter lands in <defs>
```

`Filter(...)` collects every primitive its primitives read, in dependency order, so you only name the
last step. `a >> b` wires `b` to read `a` and returns `b`, which reads left to right:

```python
step = svg.FeGaussianBlur(2, in_="SourceAlpha") >> svg.FeOffset(3, 3)
glow = svg.Filter(svg.FeMerge(step, "SourceGraphic"))

lit = svg.Document(80, 60)
lit.rect(0, 0, 80, 60, fill="#334155")
lit.rect(10, 10, 50, 30, fill="gold", filter=glow)
```

SVG 1.1 gives an element a single `filter`, so effects stack by chaining whole filters: `f1 >> f2` is
one filter that applies `f1`, then `f2` to its result.

```python
soft = svg.Filter(svg.FeGaussianBlur(1))
stacked = soft >> drop
print(len(stacked.primitives))

blurred = svg.Document(80, 60)
blurred.rect(10, 10, 50, 30, fill="gold", filter=stacked)       # blur first, then the shadow
```

## Combining filters

Filters combine with operators, and every operator returns a new filter, leaving its operands as they
were. Primitives work as operands too, standing for the filter of their graph, and an empty `svg.Filter()`
stands for the element itself.

| Operator | Meaning | SVG |
|---|---|---|
| `f >> g` | chain: `g` runs on `f`'s result | `g`'s `SourceGraphic` reads `f`'s output |
| `f + g` | layer: both run on the element, `g`'s result over `f`'s | one `feMerge` |
| `f \| g` | blend: both run on the element, `g` blended onto `f` with `screen` | one `feBlend` |
| `f.blend(g, mode=)` | blend with any mode (`"multiply"`, `"overlay"`, `"soft-light"`, ...) | one `feBlend` |
| `f += g`, `f \|= g` | the same, in place | |
| `f.strength(amount)` | mix the result with the element, 0..1 | arithmetic `feComposite` |
| `svg.Filter.from_image(source)` | a picture or element as a filter | one `feImage` |

`+` stacks: each operand runs on the element and the later result goes on top. A blurred copy moved
to the right goes under the crisp element with `ghost + element` and over it with `element + ghost`.
`+` is associative, so `a + b + c` is one flat stack, and its region covers the regions the operands set.

```python
element = svg.Filter()                       # an empty filter stands for the element itself
ghost = svg.Filter(svg.FeGaussianBlur(3), svg.FeOffset(14, 0), x="-20%", y="-20%", width="200%", height="140%")
layered = svg.Document(240, 60)
layered.rect(0, 0, 240, 60, fill="#1e293b")
layered.circle(30, 30, 16, fill="gold", filter=ghost + element)
layered.circle(110, 30, 16, fill="gold", filter=element + ghost)
layered.circle(190, 30, 16, fill="gold", filter=svg.filters.drop_shadow(4, 4, blur=2) + ghost + element)
```

`|` blends instead of stacking. Its mode is `screen`, which only lightens and gives the same picture
in either order, so a glow or a light texture brightens what it falls on; plain stacking is already
`+`. `.blend(g, mode=)` takes any `feBlend` mode, with `-` or `_` in the name. The stripes are a
picture turned into a filter (see [Images as sources](#images-as-sources)).

```python
import numpy as np

stripes = np.zeros((8, 8, 3))
stripes[::2] = (1.0, 0.6, 0.1)
lines = svg.Filter.from_image(stripes, x=0, y=0, width=1, height=1, preserve_aspect_ratio="none")
blended = svg.Document(240, 60)
blended.rect(0, 0, 240, 60, fill="#f1f5f9")
blended.rect(10, 10, 60, 40, fill="#2563eb", filter=element | lines)
blended.rect(90, 10, 60, 40, fill="#2563eb", filter=element.blend(lines, mode="multiply"))
blended.rect(170, 10, 60, 40, fill="#2563eb", filter=element.blend(lines, mode="color_dodge"))
```

`f.strength(amount)` dials an effect down: a new filter mixing its result with the unfiltered
element, from 0 (no effect) to 1 (the full effect).

```python
dialed = svg.Document(240, 60)
dialed.rect(0, 0, 240, 60, fill="#1e293b")
for x, amount in [(40, 0.25), (120, 0.5), (200, 1.0)]:
    dialed.circle(x, 30, 16, fill="gold", filter=svg.filters.blur(5).strength(amount))
```

Operators build filters; elements take them with `el.filter = f` (in place) or `el.filtered(f)`
(a new element, the original untouched). Adding a filter to an element (`rect + f`) raises a
`TypeError` that says so, and other operators (`-`, `&`, `*`, `@`, ...) raise one naming `>>`, `+`
and `|`.

```python
card = svg.rect(10, 10, 60, 40, fill="gold")
softened = card.filtered(svg.filters.blur(2))   # card itself stays sharp
print(card.get("filter"), softened.get("filter").element.tag)
```

## Images as sources

`svg.Filter.from_image(source)` is a filter whose output is a picture: an `svg.Image`, a pixel array, a
local file (embedded) or URL (linked), or any element. Layer, blend or chain it like any other filter.
The picture fills the filter region; `x=0, y=0, width=1, height=1` lays it exactly over the element.

```python
ramp = np.zeros((16, 16, 3))
ramp[..., 0] = np.linspace(0, 1, 16)
ramp[..., 2] = np.linspace(1, 0, 16)[:, None]
backdrop = svg.Filter.from_image(ramp, x=0, y=0, width=1, height=1, preserve_aspect_ratio="none")
dot = svg.Filter.from_image(svg.circle(200, 30, 12, fill="white"))

pictured = svg.Document(240, 60)
pictured.rect(10, 10, 60, 40, fill="gold", filter=backdrop)                                  # the picture
pictured.circle(120, 30, 18, fill="gold", filter=backdrop + element)                         # element on top
pictured.rect(170, 10, 60, 40, fill="gold", filter=(backdrop + dot) >> svg.filters.blur(1))  # then blurred
```

Embedded pictures render in every viewer and in PNG/PDF export. An element source is referenced from
`<defs>`: PNG/PDF export and Chromium draw it, Firefox does not.

Ready-made filters live in `svg.filters` (`drop_shadow`, `glow`, `long_shadow`, `outline`, `goo`, ...),
with patterns, gradients, markers and effects beside them; see the [Presets guide](presets.md).
