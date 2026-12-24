# Shapes, presets, fonts and themes

Shapes, sizes, patterns, interactions and fonts register the same way as an effect
({doc}`index`): decorate a function, or call the registry with the entry.

```python
import svgwriter as svg


@svg.registry.shape(name="badge")
def round_badge(cx: float, cy: float, r: float, **kwargs) -> svg.Circle:
    return svg.Circle(cx, cy, r, **kwargs)


svg.registry.size("poster-50x70", "50cm", "70cm")


@svg.registry.pattern
def pavers(*, size: float = 12, color: str = "firebrick") -> svg.Pattern:
    mortar = svg.rect(0, 0, size, size / 2, fill=color, stroke="white")
    return svg.Pattern(mortar, width=size, height=size / 2, pattern_units="userSpaceOnUse")


@svg.registry.interaction
def glow(element: svg.Element, *, color: str = "gold") -> None:
    element.interact.hover(stroke=color, stroke_width=3)


print(svg.Document(size="poster-50x70").root.get("width"))   # the size, by name
doc = svg.Document(100, 60)
badge = doc.add(svg.registry.shape.get("badge")(30, 30, 25, fill=svg.patterns.pavers()))
badge.interact.glow(color="orange")

[brand] = svg.registry.font(svg.Typeface("serif").faces[0].data, name="Brand Serif")
doc.text("Brand", x=5, y=55, font_family=brand)       # measured, outlined and rendered with the file

for kind, name in [("shape", "badge"), ("size", "poster-50x70"), ("pattern", "pavers"),
                   ("interaction", "glow"), ("font", "Brand Serif")]:
    getattr(svg.registry, kind).unregister(name)
doc
```

| Entry | Registered as | Used as | More |
| --- | --- | --- | --- |
| shape | a function returning an element | `svg.registry.shape.get(name)(...)`, `svgwriter shapes`, `svgwriter draw NAME` | [Several shapes in one path](../paths.md#several-shapes-in-one-path) |
| size | a name, width and height | `Document(size=name)`, `svg.sizes.<name>`, a project's `size` | [Page sizes](../export.md#page-sizes) |
| pattern | a function of keyword options returning an `svg.Pattern` | `svg.patterns.<name>(...)`, `fill=` | [Your own pattern](../presets.md#your-own-pattern) |
| interaction | `f(element, *, option=default)` | `el.interact.<name>(...)` | [Started by a click or hover](../animation.md#started-by-a-click-or-hover) |
| font | a file, folder or bytes, with `name=` | `font_family=name`; it returns the families it added | [Registering fonts by name](../text.md#registering-fonts-by-name) |
| theme | an `svg.Theme` | `Document(theme=name)`, `svg.themes.get(name)` | [Themes](#themes) |


## Element classes

A component or a new element subclasses an element class (see {doc}`../components`). These class-level
names are the extension API every element carries; anything starting with `_` is internal.

| name | kind | meaning |
|---|---|---|
| `tag` | class attribute | the SVG tag the class writes and reads |
| `category` | class attribute | its `svg.elements.Category` (shape, container, text content, ...) |
| `namespace` | class attribute | the XML namespace of a foreign element; None for SVG |
| `geometry_attributes` | class attribute | attributes whose change moves the outline, so cached boxes reset |
| `point_attributes` | class attribute | `(x, y)` attribute pairs that transforms map as points |
| `Element.lookup(tag)` | classmethod | the class registered for a tag |
| `Element.registered(category=None)` | classmethod | every registered class by tag |
| `element.home` | property | the copy a per-frame animation starts each frame from |

```python
print(svg.Element.lookup("rect") is svg.Rect, svg.Rect.category, svg.Rect.namespace)
print(sorted(svg.Rect.geometry_attributes), svg.Line.point_attributes)
print(len(svg.Element.registered(svg.elements.Category.SHAPE)))
```

## Themes

A theme registers as an object, under its own name; {doc}`../themes` covers building one.

```python
brand = svg.themes.get("default").replace(name="brand", palette={"primary": "#ff6600"})
svg.registry.theme(brand)
doc = svg.Document(120, 60, theme="brand")
doc.rect(10, 10, 100, 40, rx=6).as_role("box")          # the brand's primary color, by role
doc.text("Brand", x=60, y=36, text_anchor="middle", font_size=20).as_role("title")
svg.registry.theme.unregister("brand")
doc
```

