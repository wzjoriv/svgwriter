"""Components: browse them (``list``, ``get``, ``swatches``) and make them (``@vs.component``).

A component is an element class or a function marked with ``@vs.component``: it is listed here, a class
draws itself from typed parameters, and saved files keep the arguments next to the plain SVG, so opening
the file calls the class or function again. The library's own shape classes
(``vs.paths.Star``) and layouts (``vs.VStack``) are components too, under the categories ``"shapes"`` and
``"layout"``.

Examples
--------
>>> import vecscript as vs
>>> "star" in vs.components.list(), "star" in vs.components.list(category="shapes")
(True, True)
"""

from __future__ import annotations

import builtins
from typing import TYPE_CHECKING, Any

from .._internal._component import COMPONENTS, component
from .._internal._presets import browsing

if TYPE_CHECKING:
    from collections.abc import Callable

    from .._internal._component import FunctionComponent
    from ..document import Document

# -- built-in component names for type checkers (python scripts/dev.py vecscript component-names write)
if TYPE_CHECKING:
    import vecscript
    import vecscript.library.charts
    import vecscript.library.code
    import vecscript.library.components
    import vecscript.library.geo
    import vecscript.library.mockups
    import vecscript.library.paths
    import vecscript.library.scene3d.model
    import vecscript.library.scene3d.view
    import vecscript.library.ui
    import vecscript.model.layout

    class _ChartsComponents:
        """The built-in components under ``charts.``."""

        area: type[vecscript.library.charts.Area]
        Area: type[vecscript.library.charts.Area]
        axis: type[vecscript.library.charts.Axis]
        Axis: type[vecscript.library.charts.Axis]
        band: type[vecscript.library.charts.Band]
        Band: type[vecscript.library.charts.Band]
        bar: type[vecscript.library.charts.Bar]
        Bar: type[vecscript.library.charts.Bar]
        colorbar: type[vecscript.library.charts.ColorBar]
        ColorBar: type[vecscript.library.charts.ColorBar]
        donut: type[vecscript.library.charts.Donut]
        Donut: type[vecscript.library.charts.Donut]
        histogram: type[vecscript.library.charts.Histogram]
        Histogram: type[vecscript.library.charts.Histogram]
        legend: type[vecscript.library.charts.Legend]
        Legend: type[vecscript.library.charts.Legend]
        line: type[vecscript.library.charts.Line]
        Line: type[vecscript.library.charts.Line]
        note: type[vecscript.library.charts.Note]
        Note: type[vecscript.library.charts.Note]
        pie: type[vecscript.library.charts.Pie]
        Pie: type[vecscript.library.charts.Pie]
        plot: type[vecscript.library.charts.Plot]
        Plot: type[vecscript.library.charts.Plot]
        rule: type[vecscript.library.charts.Rule]
        Rule: type[vecscript.library.charts.Rule]
        scatter: type[vecscript.library.charts.Scatter]
        Scatter: type[vecscript.library.charts.Scatter]
        title: type[vecscript.library.charts.Title]
        Title: type[vecscript.library.charts.Title]

        def __getattr__(self, name: str) -> Any: ...

    class _FormatsComponents:
        """The built-in components under ``formats.``."""

        pptx_text: Any
        PptxText: Any

        def __getattr__(self, name: str) -> Any: ...

    class _GeoComponents:
        """The built-in components under ``geo.``."""

        legend: type[vecscript.library.geo.Legend]
        Legend: type[vecscript.library.geo.Legend]
        north_arrow: type[vecscript.library.geo.NorthArrow]
        NorthArrow: type[vecscript.library.geo.NorthArrow]
        scale_bar: type[vecscript.library.geo.ScaleBar]
        ScaleBar: type[vecscript.library.geo.ScaleBar]

        def __getattr__(self, name: str) -> Any: ...

    class _MockupsComponents:
        """The built-in components under ``mockups.``."""

        browser: type[vecscript.library.mockups.Browser]
        Browser: type[vecscript.library.mockups.Browser]
        editor: type[vecscript.library.mockups.Editor]
        Editor: type[vecscript.library.mockups.Editor]
        laptop: type[vecscript.library.mockups.Laptop]
        Laptop: type[vecscript.library.mockups.Laptop]
        phone: type[vecscript.library.mockups.Phone]
        Phone: type[vecscript.library.mockups.Phone]
        tablet: type[vecscript.library.mockups.Tablet]
        Tablet: type[vecscript.library.mockups.Tablet]
        terminal: type[vecscript.library.mockups.Terminal]
        Terminal: type[vecscript.library.mockups.Terminal]
        window: type[vecscript.library.mockups.Window]
        Window: type[vecscript.library.mockups.Window]

        def __getattr__(self, name: str) -> Any: ...

    class _Scene3DComponents:
        """The built-in components under ``scene3d.``."""

        model: type[vecscript.library.scene3d.model.Model3D]
        view: type[vecscript.library.scene3d.view.View3D]

        def __getattr__(self, name: str) -> Any: ...

    class _UiComponents:
        """The built-in components under ``ui.``."""

        alert: type[vecscript.library.ui.Alert]
        Alert: type[vecscript.library.ui.Alert]
        avatar: type[vecscript.library.ui.Avatar]
        Avatar: type[vecscript.library.ui.Avatar]
        badge: type[vecscript.library.ui.Badge]
        Badge: type[vecscript.library.ui.Badge]
        breadcrumbs: type[vecscript.library.ui.Breadcrumbs]
        Breadcrumbs: type[vecscript.library.ui.Breadcrumbs]
        button: type[vecscript.library.ui.Button]
        Button: type[vecscript.library.ui.Button]
        card: type[vecscript.library.ui.Card]
        Card: type[vecscript.library.ui.Card]
        chat_bubble: type[vecscript.library.ui.ChatBubble]
        ChatBubble: type[vecscript.library.ui.ChatBubble]
        checkbox: type[vecscript.library.ui.Checkbox]
        Checkbox: type[vecscript.library.ui.Checkbox]
        divider: type[vecscript.library.ui.Divider]
        Divider: type[vecscript.library.ui.Divider]
        kbd: type[vecscript.library.ui.Kbd]
        Kbd: type[vecscript.library.ui.Kbd]
        key_value_list: type[vecscript.library.ui.KeyValueList]
        KeyValueList: type[vecscript.library.ui.KeyValueList]
        progress_bar: type[vecscript.library.ui.ProgressBar]
        ProgressBar: type[vecscript.library.ui.ProgressBar]
        progress_ring: type[vecscript.library.ui.ProgressRing]
        ProgressRing: type[vecscript.library.ui.ProgressRing]
        radio: type[vecscript.library.ui.Radio]
        Radio: type[vecscript.library.ui.Radio]
        rating: type[vecscript.library.ui.Rating]
        Rating: type[vecscript.library.ui.Rating]
        slider: type[vecscript.library.ui.Slider]
        Slider: type[vecscript.library.ui.Slider]
        stat: type[vecscript.library.ui.Stat]
        Stat: type[vecscript.library.ui.Stat]
        steps: type[vecscript.library.ui.Steps]
        Steps: type[vecscript.library.ui.Steps]
        table: type[vecscript.library.ui.Table]
        Table: type[vecscript.library.ui.Table]
        tabs: type[vecscript.library.ui.Tabs]
        Tabs: type[vecscript.library.ui.Tabs]
        timeline: type[vecscript.library.ui.Timeline]
        Timeline: type[vecscript.library.ui.Timeline]
        toggle: type[vecscript.library.ui.Toggle]
        Toggle: type[vecscript.library.ui.Toggle]

        def __getattr__(self, name: str) -> Any: ...

    arc: type[vecscript.library.paths.Arc]
    Arc: type[vecscript.library.paths.Arc]
    arrow: type[vecscript.library.paths.Arrow]
    Arrow: type[vecscript.library.paths.Arrow]
    callout: type[vecscript.model.layout.Callout]
    Callout: type[vecscript.model.layout.Callout]
    cascade: type[vecscript.model.layout.Cascade]
    Cascade: type[vecscript.model.layout.Cascade]
    code_block: type[vecscript.library.code.CodeBlock]
    CodeBlock: type[vecscript.library.code.CodeBlock]
    cross: type[vecscript.library.paths.Cross]
    Cross: type[vecscript.library.paths.Cross]
    emoji: vecscript.library.components.FunctionComponent[..., Any]
    gear: type[vecscript.library.paths.Gear]
    Gear: type[vecscript.library.paths.Gear]
    grid: type[vecscript.model.layout.Grid]
    Grid: type[vecscript.model.layout.Grid]
    heart: type[vecscript.library.paths.Heart]
    Heart: type[vecscript.library.paths.Heart]
    hstack: type[vecscript.model.layout.HStack]
    HStack: type[vecscript.model.layout.HStack]
    icon: vecscript.library.components.FunctionComponent[..., Any]
    overlay: type[vecscript.model.layout.Overlay]
    Overlay: type[vecscript.model.layout.Overlay]
    regular_polygon: type[vecscript.library.paths.RegularPolygon]
    RegularPolygon: type[vecscript.library.paths.RegularPolygon]
    rounded_rect: type[vecscript.library.paths.RoundedRect]
    RoundedRect: type[vecscript.library.paths.RoundedRect]
    spacer: type[vecscript.model.layout.Spacer]
    Spacer: type[vecscript.model.layout.Spacer]
    spiral: type[vecscript.library.paths.Spiral]
    Spiral: type[vecscript.library.paths.Spiral]
    star: type[vecscript.library.paths.Star]
    Star: type[vecscript.library.paths.Star]
    text_block: type[vecscript.model.layout.TextBlock]
    TextBlock: type[vecscript.model.layout.TextBlock]
    vstack: type[vecscript.model.layout.VStack]
    VStack: type[vecscript.model.layout.VStack]
    wave: type[vecscript.library.paths.Wave]
    Wave: type[vecscript.library.paths.Wave]
    charts: _ChartsComponents
    formats: _FormatsComponents
    geo: _GeoComponents
    mockups: _MockupsComponents
    scene3d: _Scene3DComponents
    ui: _UiComponents
# -- end of built-in component names


__all__ = ["categories", "component", "get", "list", "swatches"]

_UNSORTED = "other"
"""The category of components that declare none."""

get: Callable[[str], type | FunctionComponent[..., Any]]
_all, get, _sheet = browsing(COMPONENTS, __name__)


def list(category: str | None = None, *, tag: str | None = None) -> builtins.list[str]:  # noqa: A001
    """Every component name, built-in and registered, alphabetically; or those of one category or tag.

    Parameters
    ----------
    category : str, optional
        Only the components that declared this category (``"shapes"``). Defaults to None, all of them.
    tag : str, optional
        Only the components that declared this tag, a finer group within a category (``"device"`` among the
        ``"mockups"``). Defaults to None, any.

    Returns
    -------
    list of str
        The names.

    Examples
    --------
    >>> import vecscript as vs
    >>> "vstack" in vs.components.list("layout"), "vstack" in vs.components.list("shapes")
    (True, False)
    >>> vs.components.list("mockups", tag="device")
    ['mockups.laptop', 'mockups.phone', 'mockups.tablet']
    """
    names = _all()
    if category is not None:
        names = [name for name in names if (COMPONENTS.category_of(name) or _UNSORTED) == category]
    if tag is not None:
        names = [name for name in names if tag in COMPONENTS.tags_of(name)]
    return names


def categories() -> builtins.list[str]:
    """The categories components declared, alphabetically (``"other"`` for those without one).

    Returns
    -------
    list of str
        The category names.

    Examples
    --------
    >>> import vecscript as vs
    >>> {"layout", "shapes"} <= set(vs.components.categories())
    True
    """
    return sorted({COMPONENTS.category_of(name) or _UNSORTED for name in _all()})


def swatches(category: str | None = None, *, tag: str | None = None) -> Document:
    """A sheet of every component drawn from its preview, one section per category; or those of one category or tag.

    Parameters
    ----------
    category : str, optional
        Only the components that declared this category, as :func:`list` takes it. Defaults to None, all of them.
    tag : str, optional
        Only the components that declared this tag. Defaults to None, any.

    Returns
    -------
    Document
        The sheet; a notebook shows it.

    Raises
    ------
    ValueError
        If no component has the category and tag; the message names the close categories.

    Examples
    --------
    >>> import vecscript as vs
    >>> vs.components.swatches().width > 0
    True
    >>> swatches = vs.components.swatches("mockups", tag="device")
    >>> swatches.width > 0
    True
    """
    from .._internal._messages import suggest
    from .._internal._previews import registry_picture
    from ..document import Document

    margin, gap = 8.0, 16.0
    groups = [(name, list(name, tag=tag)) for name in categories() if category is None or name == category]
    pictures = [registry_picture(COMPONENTS, names=names, title=name) for name, names in groups if names]
    if not pictures:
        hint = suggest(category, categories()) if category is not None and tag is None else ""
        asked = " and ".join(f"{kind} {value!r}" for kind, value in (("category", category), ("tag", tag)) if value)
        raise ValueError(f"no component has {asked}{hint} (vs.components.categories() lists the categories)")
    boxes = [picture.visual_bbox for picture in pictures]
    width = max(box.width for box in boxes) + 2 * margin
    height = sum(box.height for box in boxes) + gap * (len(boxes) - 1) + 2 * margin
    doc = Document(width, height)
    y = margin
    for picture, box in zip(pictures, boxes, strict=True):
        doc.add(picture)
        picture.translate(margin - box.x, y - box.y)
        y += box.height + gap
    return doc


def _key(name: str) -> str:
    return name.replace("_", "").replace(".", "").lower()


def _resolve(prefix: str, name: str) -> Any:
    """The component or namespace *name* stands for under *prefix* (``""`` at the top)."""
    full = f"{prefix}.{name}" if prefix else name
    found = COMPONENTS.find(full)
    if found is not None:
        return found
    start = f"{prefix}." if prefix else ""
    local = [entry[len(start):] for entry in _all() if entry.startswith(start)]
    for entry in local:
        if "." not in entry and _key(entry) == _key(name):
            return COMPONENTS.get(start + entry)
    if any(entry.startswith(f"{name}.") for entry in local):
        return _ComponentGroup(full)
    raise COMPONENTS._missing(full, attribute=True)


def _listing(prefix: str) -> builtins.list[str]:
    """The names under *prefix*: registered names, class names and nested prefixes."""
    start = f"{prefix}." if prefix else ""
    names: set[str] = set()
    for entry in _all():
        if not entry.startswith(start):
            continue
        local = entry[len(start):]
        head, dot, _ = local.partition(".")
        if dot:
            names.add(head)
            continue
        names.add(local)
        spelled = getattr(COMPONENTS.find(entry), "__name__", None)
        if isinstance(spelled, str) and _key(spelled) == _key(local):
            names.add(spelled)
    return sorted(names)


class _ComponentGroup:
    """The components under a dotted prefix (``vs.components.charts``): read them as attributes.

    Parameters
    ----------
    prefix : str
        The names' common start, without the last dot (``"charts"``).

    Examples
    --------
    >>> import vecscript as vs
    >>> vs.components.charts.bar is vs.components.charts.Bar is vs.charts.Bar
    True
    >>> "Bar" in dir(vs.components.charts)
    True
    """

    __slots__ = ("prefix",)

    def __init__(self, prefix: str) -> None:
        self.prefix = prefix

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return _resolve(self.prefix, name)

    def __dir__(self) -> builtins.list[str]:
        return _listing(self.prefix)

    def __repr__(self) -> str:
        return f"<components {self.prefix}.*: {', '.join(_listing(self.prefix))}>"


def __getattr__(name: str) -> Any:
    """A component by name (``vs.components.star``), by class name (``vs.components.Star``), or the group
    under a dotted prefix (``vs.components.charts``)."""
    if name.startswith("_"):
        raise AttributeError(name)
    return _resolve("", name)


def __dir__() -> builtins.list[str]:
    return sorted({*__all__, *_listing("")})
