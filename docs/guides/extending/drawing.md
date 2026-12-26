# Shapes, presets, fonts and themes

Shapes, sizes, patterns, interactions and fonts register the same way as an effect
({doc}`index`): decorate a function, or call the registry with the entry.

```python
import vecscript as vs


@vs.registry.shape(name="badge")
def round_badge(cx: float, cy: float, r: float, **kwargs) -> vs.Circle:
    return vs.Circle(cx, cy, r, **kwargs)


vs.registry.size("poster-50x70", "50cm", "70cm")


@vs.registry.pattern
def pavers(*, size: float = 12, color: str = "firebrick") -> vs.Pattern:
    mortar = vs.rect(0, 0, size, size / 2, fill=color, stroke="white")
    return vs.Pattern(mortar, width=size, height=size / 2, pattern_units="userSpaceOnUse")


@vs.registry.interaction
def my_glow(element: vs.Element, *, color: str = "gold") -> None:
    element.interact.hover(stroke=color, stroke_width=3)


print(vs.Document(size="poster-50x70").root.get("width"))   # the size, by name
doc = vs.Document(100, 60)
badge = doc.add(vs.registry.shape.get("badge")(30, 30, 25, fill=vs.patterns.pavers()))
badge.interact.my_glow(color="orange")

[brand] = vs.registry.font(vs.Typeface("serif").faces[0].data, name="Brand Serif")
doc.text("Brand", x=5, y=55, font_family=brand)       # measured, outlined and rendered with the file

for kind, name in [("shape", "badge"), ("size", "poster-50x70"), ("pattern", "pavers"),
                   ("interaction", "my_glow"), ("font", "Brand Serif")]:
    getattr(vs.registry, kind).unregister(name)
doc
```

| Entry | Registered as | Used as | More |
| --- | --- | --- | --- |
| shape | a function returning an element | `vs.registry.shape.get(name)(...)`, `vecscript shapes`, `vecscript draw NAME` | [Several shapes in one path](../paths.md#several-shapes-in-one-path) |
| size | a name, width and height | `Document(size=name)`, `vs.sizes.<name>`, a project's `size` | [Page sizes](../export.md#page-sizes) |
| pattern | a function of keyword options returning an `vs.Pattern` | `vs.patterns.<name>(...)`, `fill=` | [Your own pattern](../presets.md#your-own-pattern) |
| interaction | `f(element, *, option=default)` | `el.interact.<name>(...)` | [Started by a click or hover](../animation.md#started-by-a-click-or-hover) |
| font | a file, folder or bytes, with `name=` | `font_family=name`; it returns the families it added | [Registering fonts by name](../text.md#registering-fonts-by-name) |
| theme | an `vs.Theme` | `Document(theme=name)`, `vs.themes.get(name)` | [Themes](#themes) |


## Element classes

A component or a new element subclasses an element class (see {doc}`../components`). These class-level
names are the extension API every element carries; anything starting with `_` is internal.

| name | kind | meaning |
|---|---|---|
| `tag` | class attribute | the SVG tag the class writes and reads |
| `category` | class attribute | its `vs.elements.Category` (shape, container, text content, ...) |
| `namespace` | class attribute | the XML namespace of a foreign element; None for SVG |
| `geometry_attributes` | class attribute | attributes whose change moves the outline, so cached boxes reset |
| `point_attributes` | class attribute | `(x, y)` attribute pairs that transforms map as points |
| `Element.lookup(tag)` | classmethod | the class registered for a tag |
| `Element.registered(category=None)` | classmethod | every registered class by tag |
| `element.home` | property | the copy a per-frame animation starts each frame from |

```python
print(vs.Element.lookup("rect") is vs.Rect, vs.Rect.category, vs.Rect.namespace)
print(sorted(vs.Rect.geometry_attributes), vs.Line.point_attributes)
print(len(vs.Element.registered(vs.elements.Category.SHAPE)))
```

## Themes

A theme registers as an object, under its own name; {doc}`../themes` covers building one.

```python
brand = vs.themes.get("default").replace(name="brand", palette={"primary": "#ff6600"})
vs.registry.theme(brand)
doc = vs.Document(120, 60, theme="brand")
doc.rect(10, 10, 100, 40, rx=6).as_role("box")          # the brand's primary color, by role
doc.text("Brand", x=60, y=36, text_anchor="middle", font_size=20).as_role("title")
vs.registry.theme.unregister("brand")
doc
```

