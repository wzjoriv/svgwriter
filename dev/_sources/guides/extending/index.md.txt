# Extending

Everything you can add to svgwriter lives in one place, `svg.registry.<kind>`: a look for any element, an
animation, a theme, a file format. You register a function or object under a name, and it shows up where
the built-in ones do, by that name. {doc}`../../development/registries` lists every registry, what one
entry is and where it shows up.

## Your first entry: an effect

An effect styles any element. Register a function of the element and its options, and every element has
it as `el.effect.<name>()`:

```python
import svgwriter as svg


@svg.registry.effect
def ember(element: svg.Element, *, color: str = "#f97316") -> None:
    element.fill = svg.gradients.blend("#fde68a", color, "#7f1d1d", angle=-90)
    element.filter = svg.filters.glow(3, color=color)


doc = svg.Document(100, 60)
doc.circle(50, 30, 20).effect.ember(color="#dc2626")
print("ember" in svg.registry.effect.list())
svg.registry.effect.unregister("ember")          # tests and notebooks can clean up
doc
```

The first positional parameter is what the entry works on, and every option is keyword-only with a
default; svgwriter checks this when the function is decorated, so a mistake shows up at once. Type your
entries with `svg.types`, which names every input form the API accepts (`svg.types.PointLike`,
`svg.types.ColorLike`, `svg.types.LengthLike`, ...), so an entry that forwards to svgwriter takes exactly
what svgwriter takes.


## How every registry works

Each registry adds with `register` (or as a decorator), lists with `list()`, looks up with `get(name)` and
removes with `unregister(name)`; an unknown name raises `svg.errors.UnknownNameError` with the closest
names. {doc}`../../development/registries` has the details.

## By kind

- {doc}`drawing`: shapes, sizes, patterns, interactions, fonts and themes
- {doc}`motion`: animations, events and interpolators
- {doc}`formats`: file formats, objects that draw themselves, converters and renderers
- {doc}`project-presets`: starter folders for `svgwriter new`
- {doc}`packages`: ship your entries as a pip-installable package

```{toctree}
:hidden:
:maxdepth: 1

drawing
motion
formats
project-presets
packages
```
