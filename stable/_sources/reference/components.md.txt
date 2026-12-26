# Components

Reusable drawings that save as their own class and open again as it: `@svg.component` on a function, or on
any element class to list it and draw it from typed parameters. See the [Components guide](../guides/components.md).

```{eval-rst}
.. automodule:: svgwriter.library.components
   :members:
   :show-inheritance:
```

## Mockups

Devices and windows drawn around content: phones, tablets, laptops, browsers, app windows, code editors
and terminals, the classes of `svg.mockups` on the base `Mockup`, registered as the components
`mockups.phone`, `mockups.tablet`, `mockups.laptop` (tagged `device`), `mockups.browser`, `mockups.window`,
`mockups.editor` and `mockups.terminal` (tagged `window`). See the [Mockups guide](../guides/mockups.md).

```{eval-rst}
.. automodule:: svgwriter.library.mockups
   :members:
   :show-inheritance:
```

## Code blocks

Source code as highlighted SVG text, the component `code_block`. See [Code blocks](../guides/mockups.md#code-blocks).

```{eval-rst}
.. automodule:: svgwriter.library.code
   :members:
   :show-inheritance:
```

## Interface components

Buttons, badges, keys, avatars, switches, checkboxes, sliders, progress bars and rings, ratings, tables,
key-value lists, statistics, timelines, tabs, breadcrumbs, steps, alerts, dividers and cards: the classes of
`svg.ui`, registered as the components `ui.button`, `ui.badge`, ... in the `ui` category. See the
[Interface components guide](../guides/ui.md).

```{eval-rst}
.. automodule:: svgwriter.library.ui
   :members:
   :show-inheritance:
```
