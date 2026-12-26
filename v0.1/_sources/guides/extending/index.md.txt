# Extending

Everything you can add to vecscript lives in one place, `vs.registry.<kind>`: a look for any element, an
animation, a theme, a file format. You register a function or object under a name, and it shows up where
the built-in ones do, by that name. {doc}`../../development/registries` lists every registry, what one
entry is and where it shows up.

## Your first entry: an effect

An effect styles any element. Register a function of the element and its options, and every element has
it as `el.effect.<name>()`:

```python
import vecscript as vs


@vs.registry.effect
def ember(element: vs.Element, *, color: str = "#f97316") -> None:
    element.fill = vs.gradients.blend("#fde68a", color, "#7f1d1d", angle=-90)
    element.filter = vs.filters.glow(3, color=color)


doc = vs.Document(100, 60)
doc.circle(50, 30, 20).effect.ember(color="#dc2626")
print("ember" in vs.registry.effect.list())
vs.registry.effect.unregister("ember")          # tests and notebooks can clean up
doc
```

The first positional parameter is what the entry works on, and every option is keyword-only with a
default; vecscript checks this when the function is decorated, so a mistake shows up at once. Type your
entries with `vs.types`, which names every input form the API accepts (`vs.types.PointLike`,
`vs.types.ColorLike`, `vs.types.LengthLike`, ...), so an entry that forwards to vecscript takes exactly
what vecscript takes.


## How every registry works

Each registry adds with `register` (or as a decorator), lists with `list()`, looks up with `get(name)` and
removes with `unregister(name)`; an unknown name raises `vs.errors.UnknownNameError` with the closest
names. {doc}`../../development/registries` has the details.

## By kind

These pages build entries of several kinds side by side:

- {doc}`drawing`: shapes, sizes, patterns, interactions, fonts and themes
- {doc}`motion`: animations, events and interpolators
- {doc}`formats`: file formats, clipboard entries, objects that draw themselves, converters and renderers
- {doc}`project-presets`: starter folders for `vecscript new`
- {doc}`packages`: ship your entries as a pip-installable package

The other kinds are shown next to the built-in entries they join:

| Registry | Guide |
| --- | --- |
| `vs.registry.component` | [Components from packages](../components.md#components-from-packages) |
| `vs.registry.icon` | [Your own icon](../icons.md#your-own-icon) |
| `vs.registry.gradient`, `marker`, `pattern`, `effect` | [Presets of your own](../presets.md#presets-of-your-own) |
| `vs.registry.filter` | [Your own filter](../filters.md#your-own-filter) |
| `vs.registry.path_effect` | [Path effects](../paths.md#path-effects) |
| `vs.registry.callout` | [Callouts](../layout.md#callouts) |
| `vs.registry.colormap` | [Colormaps](../colors.md#colormaps) |
| `vs.registry.color_space`, `profile` | [Your own color spaces and profiles](../colors.md#your-own-color-spaces-and-profiles) |
| `vs.registry.shape3d`, `material`, `renderer3d` | [Meshes](../3d.md#meshes), [Materials](../3d.md#materials), [Renderers](../3d.md#renderers) |
| `vs.registry.video_backend` | [Choosing a video backend](../scenes-and-video.md#choosing-a-video-backend) |

```{toctree}
:hidden:
:maxdepth: 1

drawing
motion
formats
project-presets
packages
```
