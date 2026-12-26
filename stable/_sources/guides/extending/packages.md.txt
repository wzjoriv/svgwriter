# Write an extension

An extension is an ordinary Python package that adds components, themes, effects, formats or any other
registry entry to svgwriter. Once it is installed with pip, its entries show up in svgwriter without an
import: each one is announced through an entry point in the `svgwriter.<kind>` group, and svgwriter loads
it the first time the name is needed.

## Layout

The package folder sits at the top of the project, next to `pyproject.toml`, the way svgwriter itself is
laid out:

```text
svgwriter-avatar/
├── pyproject.toml
├── avatar/
│   ├── __init__.py
│   ├── parts.py        # components
│   ├── looks.py        # a theme and an effect
│   └── formats.py      # a file format
└── tests/
    └── test_plugin.py
```

## The code

```python
# avatar/parts.py
import svgwriter as svg


@svg.component("avatar.face", category="avatar", preview={"mood": "happy"})
def face(mood: str = "happy", color: str = "#fcd34d") -> svg.Group:
    """A round face; *mood* is ``"happy"`` or ``"sad"``."""
    smile = "M-8 4 Q0 12 8 4" if mood == "happy" else "M-8 8 Q0 0 8 8"
    return svg.group(svg.circle(0, 0, 20, fill=color),
                     svg.circle(-7, -5, 2.5), svg.circle(7, -5, 2.5),
                     svg.path(smile, fill="none", stroke="black", stroke_width=2))


@svg.component("avatar.badge", category="avatar", preview={"name": "Ada"})
class Badge(svg.Group):
    name: str = "Ada"

    def draw(self):
        return svg.VStack(face(), svg.TextBlock(self.name), gap=4)
```

```python
# avatar/looks.py
import svgwriter as svg

theme = svg.themes.get("default").replace(name="avatar", palette={"primary": "#f59e0b"})


def blush(element: svg.Element, *, color: str = "#fda4af") -> None:
    element.filter = svg.filters.glow(2, color=color)
```

```python
# avatar/formats.py
import svgwriter as svg


class Faces(svg.formats.Format, name="faces", extensions=(".faces",), binary=False):
    """One line per face: its mood."""

    def write(self, document, **options):
        return "\n".join(str(element.get("data-mood", "happy")) for element in document)
```

## Entry points

Each entry names what to load, `"module:attribute"`, or just the module for kinds that register as their
module is imported (formats register when their class is defined):

```toml
# pyproject.toml
[project]
name = "svgwriter-avatar"
version = "0.1.0"
dependencies = ["pysvgwriter"]

[build-system]
requires = ["setuptools>=64"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
include = ["avatar*"]

[project.entry-points."svgwriter.component"]
"avatar.face" = "avatar.parts:face"
"avatar.badge" = "avatar.parts:Badge"

[project.entry-points."svgwriter.theme"]
avatar = "avatar.looks:theme"

[project.entry-points."svgwriter.effect"]
blush = "avatar.looks:blush"

[project.entry-points."svgwriter.format"]
faces = "avatar.formats"
```

A function or object an entry point names is registered under the entry point's name when loading it
registered nothing; a module that registers its own entries (decorated components, `Format` classes) is
just imported. The other kinds (`shape`, `pattern`, `filter`, `animation`, `renderer`, ...) work the same
way; {doc}`../../development/registries` lists every registry, and each one's group is
`svgwriter.<kind>`.

## When entries load

Entry points load the first time a registry is listed or asked for a name it does not have, so they
cost nothing until then, and a built-in lookup such as `svg.themes.get("default").dark` never loads them. A plugin
that fails to import is reported once as a `RuntimeWarning` naming the entry point, and the rest of
svgwriter keeps working.

A package with a command line of its own ships it as its own console script
(`[project.scripts]`); the `svgwriter` command keeps to svgwriter's commands.

## A test

Check that the installed package's entries load through svgwriter, the way a user meets them, and that a
component survives a save:

```python
# tests/test_plugin.py
import svgwriter as svg


def test_components_load():
    assert {"avatar.face", "avatar.badge"} <= set(svg.components.list("avatar"))
    face = svg.components.get("avatar.face")
    doc = svg.Document(60, 60)
    doc.add(face("sad")).translate(30, 30)
    again = svg.Document.from_string(doc.to_string())
    assert again.to_string() == doc.to_string()


def test_theme_and_effect_load():
    assert "avatar" in svg.themes and "blush" in svg.registry.effect.list()
```

Run it after `pip install -e .`, so the entry points are installed.

## Naming rules

- **Components** are saved in files under their name, so names from packages must not clash: every
  component name an entry point brings in starts with the package's import name and a dot (`avatar.face`,
  `avatar.badge`). A name without the prefix is skipped with a warning. Leaving the name out also works:
  the module path (`avatar.parts.face`) already starts with the prefix. Once files are saved with a name,
  keep it: renaming opens older files as plain SVG.
- **Themes, effects, shapes and other presets** are used as attributes (`el.effect.blush()`), so their
  names are short identifiers. Pick distinctive ones; a name another package or svgwriter already uses is
  not replaced, and loading it warns naming the owner.
- **Formats** are named by their class line; give them their own extensions.
- **The package** is named for what it adds (`svgwriter-avatar` on PyPI, `avatar` to import).

When a file uses components from a package that is not installed, it still opens: every component draws as
the plain SVG it saved, and a `svg.errors.ComponentWarning` names the missing package.
