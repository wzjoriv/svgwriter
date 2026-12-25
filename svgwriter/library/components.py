"""Components: browse them (``list``, ``get``, ``swatches``) and make them (``@svg.component``).

A component is an element class or a function marked with ``@svg.component``: it is listed here, a class
draws itself from typed parameters, and saved files keep the arguments next to the plain SVG, so opening
the file calls the class or function again. The library's own shape classes
(``svg.paths.Star``) and layouts (``svg.VStack``) are components too, under the categories ``"shapes"`` and
``"layout"``.

Examples
--------
>>> import svgwriter as svg
>>> "star" in svg.components.list(), "star" in svg.components.list(category="shapes")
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

# -- built-in component names for type checkers (python scripts/dev.py svgwriter component-names write)
if TYPE_CHECKING:
    import svgwriter
    import svgwriter.library.charts
    import svgwriter.library.code
    import svgwriter.library.components
    import svgwriter.library.geo
    import svgwriter.library.mockups
    import svgwriter.library.paths
    import svgwriter.library.scene3d.model
    import svgwriter.library.scene3d.view
    import svgwriter.library.ui
    import svgwriter.model.layout

    class _ChartsComponents:
        """The built-in components under ``charts.``."""

        area: type[svgwriter.library.charts.Area]
        Area: type[svgwriter.library.charts.Area]
        axis: type[svgwriter.library.charts.Axis]
        Axis: type[svgwriter.library.charts.Axis]
        band: type[svgwriter.library.charts.Band]
        Band: type[svgwriter.library.charts.Band]
        bar: type[svgwriter.library.charts.Bar]
        Bar: type[svgwriter.library.charts.Bar]
        colorbar: type[svgwriter.library.charts.ColorBar]
        ColorBar: type[svgwriter.library.charts.ColorBar]
        donut: type[svgwriter.library.charts.Donut]
        Donut: type[svgwriter.library.charts.Donut]
        histogram: type[svgwriter.library.charts.Histogram]
        Histogram: type[svgwriter.library.charts.Histogram]
        legend: type[svgwriter.library.charts.Legend]
        Legend: type[svgwriter.library.charts.Legend]
        line: type[svgwriter.library.charts.Line]
        Line: type[svgwriter.library.charts.Line]
        note: type[svgwriter.library.charts.Note]
        Note: type[svgwriter.library.charts.Note]
        pie: type[svgwriter.library.charts.Pie]
        Pie: type[svgwriter.library.charts.Pie]
        plot: type[svgwriter.library.charts.Plot]
        Plot: type[svgwriter.library.charts.Plot]
        rule: type[svgwriter.library.charts.Rule]
        Rule: type[svgwriter.library.charts.Rule]
        scatter: type[svgwriter.library.charts.Scatter]
        Scatter: type[svgwriter.library.charts.Scatter]
        title: type[svgwriter.library.charts.Title]
        Title: type[svgwriter.library.charts.Title]

        def __getattr__(self, name: str) -> Any: ...

    class _FormatsComponents:
        """The built-in components under ``formats.``."""

        pptx_text: Any
        PptxText: Any

        def __getattr__(self, name: str) -> Any: ...

    class _GeoComponents:
        """The built-in components under ``geo.``."""

        legend: type[svgwriter.library.geo.Legend]
        Legend: type[svgwriter.library.geo.Legend]
        north_arrow: type[svgwriter.library.geo.NorthArrow]
        NorthArrow: type[svgwriter.library.geo.NorthArrow]
        scale_bar: type[svgwriter.library.geo.ScaleBar]
        ScaleBar: type[svgwriter.library.geo.ScaleBar]

        def __getattr__(self, name: str) -> Any: ...

    class _MockupsComponents:
        """The built-in components under ``mockups.``."""

        browser: type[svgwriter.library.mockups.Browser]
        Browser: type[svgwriter.library.mockups.Browser]
        editor: type[svgwriter.library.mockups.Editor]
        Editor: type[svgwriter.library.mockups.Editor]
        laptop: type[svgwriter.library.mockups.Laptop]
        Laptop: type[svgwriter.library.mockups.Laptop]
        phone: type[svgwriter.library.mockups.Phone]
        Phone: type[svgwriter.library.mockups.Phone]
        tablet: type[svgwriter.library.mockups.Tablet]
        Tablet: type[svgwriter.library.mockups.Tablet]
        terminal: type[svgwriter.library.mockups.Terminal]
        Terminal: type[svgwriter.library.mockups.Terminal]
        window: type[svgwriter.library.mockups.Window]
        Window: type[svgwriter.library.mockups.Window]

        def __getattr__(self, name: str) -> Any: ...

    class _Scene3DComponents:
        """The built-in components under ``scene3d.``."""

        model: type[svgwriter.library.scene3d.model.Model3D]
        view: type[svgwriter.library.scene3d.view.View3D]

        def __getattr__(self, name: str) -> Any: ...

    class _UiComponents:
        """The built-in components under ``ui.``."""

        alert: type[svgwriter.library.ui.Alert]
        Alert: type[svgwriter.library.ui.Alert]
        avatar: type[svgwriter.library.ui.Avatar]
        Avatar: type[svgwriter.library.ui.Avatar]
        badge: type[svgwriter.library.ui.Badge]
        Badge: type[svgwriter.library.ui.Badge]
        breadcrumbs: type[svgwriter.library.ui.Breadcrumbs]
        Breadcrumbs: type[svgwriter.library.ui.Breadcrumbs]
        button: type[svgwriter.library.ui.Button]
        Button: type[svgwriter.library.ui.Button]
        card: type[svgwriter.library.ui.Card]
        Card: type[svgwriter.library.ui.Card]
        chat_bubble: type[svgwriter.library.ui.ChatBubble]
        ChatBubble: type[svgwriter.library.ui.ChatBubble]
        checkbox: type[svgwriter.library.ui.Checkbox]
        Checkbox: type[svgwriter.library.ui.Checkbox]
        divider: type[svgwriter.library.ui.Divider]
        Divider: type[svgwriter.library.ui.Divider]
        kbd: type[svgwriter.library.ui.Kbd]
        Kbd: type[svgwriter.library.ui.Kbd]
        key_value_list: type[svgwriter.library.ui.KeyValueList]
        KeyValueList: type[svgwriter.library.ui.KeyValueList]
        progress_bar: type[svgwriter.library.ui.ProgressBar]
        ProgressBar: type[svgwriter.library.ui.ProgressBar]
        progress_ring: type[svgwriter.library.ui.ProgressRing]
        ProgressRing: type[svgwriter.library.ui.ProgressRing]
        radio: type[svgwriter.library.ui.Radio]
        Radio: type[svgwriter.library.ui.Radio]
        rating: type[svgwriter.library.ui.Rating]
        Rating: type[svgwriter.library.ui.Rating]
        slider: type[svgwriter.library.ui.Slider]
        Slider: type[svgwriter.library.ui.Slider]
        stat: type[svgwriter.library.ui.Stat]
        Stat: type[svgwriter.library.ui.Stat]
        steps: type[svgwriter.library.ui.Steps]
        Steps: type[svgwriter.library.ui.Steps]
        table: type[svgwriter.library.ui.Table]
        Table: type[svgwriter.library.ui.Table]
        tabs: type[svgwriter.library.ui.Tabs]
        Tabs: type[svgwriter.library.ui.Tabs]
        timeline: type[svgwriter.library.ui.Timeline]
        Timeline: type[svgwriter.library.ui.Timeline]
        toggle: type[svgwriter.library.ui.Toggle]
        Toggle: type[svgwriter.library.ui.Toggle]

        def __getattr__(self, name: str) -> Any: ...

    arc: type[svgwriter.library.paths.Arc]
    Arc: type[svgwriter.library.paths.Arc]
    arrow: type[svgwriter.library.paths.Arrow]
    Arrow: type[svgwriter.library.paths.Arrow]
    callout: type[svgwriter.model.layout.Callout]
    Callout: type[svgwriter.model.layout.Callout]
    cascade: type[svgwriter.model.layout.Cascade]
    Cascade: type[svgwriter.model.layout.Cascade]
    code_block: type[svgwriter.library.code.CodeBlock]
    CodeBlock: type[svgwriter.library.code.CodeBlock]
    cross: type[svgwriter.library.paths.Cross]
    Cross: type[svgwriter.library.paths.Cross]
    emoji: svgwriter.library.components.FunctionComponent[..., Any]
    gear: type[svgwriter.library.paths.Gear]
    Gear: type[svgwriter.library.paths.Gear]
    grid: type[svgwriter.model.layout.Grid]
    Grid: type[svgwriter.model.layout.Grid]
    heart: type[svgwriter.library.paths.Heart]
    Heart: type[svgwriter.library.paths.Heart]
    hstack: type[svgwriter.model.layout.HStack]
    HStack: type[svgwriter.model.layout.HStack]
    icon: svgwriter.library.components.FunctionComponent[..., Any]
    overlay: type[svgwriter.model.layout.Overlay]
    Overlay: type[svgwriter.model.layout.Overlay]
    regular_polygon: type[svgwriter.library.paths.RegularPolygon]
    RegularPolygon: type[svgwriter.library.paths.RegularPolygon]
    rounded_rect: type[svgwriter.library.paths.RoundedRect]
    RoundedRect: type[svgwriter.library.paths.RoundedRect]
    spacer: type[svgwriter.model.layout.Spacer]
    Spacer: type[svgwriter.model.layout.Spacer]
    spiral: type[svgwriter.library.paths.Spiral]
    Spiral: type[svgwriter.library.paths.Spiral]
    star: type[svgwriter.library.paths.Star]
    Star: type[svgwriter.library.paths.Star]
    text_block: type[svgwriter.model.layout.TextBlock]
    TextBlock: type[svgwriter.model.layout.TextBlock]
    vstack: type[svgwriter.model.layout.VStack]
    VStack: type[svgwriter.model.layout.VStack]
    wave: type[svgwriter.library.paths.Wave]
    Wave: type[svgwriter.library.paths.Wave]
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
    >>> import svgwriter as svg
    >>> "vstack" in svg.components.list("layout"), "vstack" in svg.components.list("shapes")
    (True, False)
    >>> svg.components.list("mockups", tag="device")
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
    >>> import svgwriter as svg
    >>> {"layout", "shapes"} <= set(svg.components.categories())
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
    >>> import svgwriter as svg
    >>> svg.components.swatches().width > 0
    True
    >>> swatches = svg.components.swatches("mockups", tag="device")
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
        raise ValueError(f"no component has {asked}{hint} (svg.components.categories() lists the categories)")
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
    """The components under a dotted prefix (``svg.components.charts``): read them as attributes.

    Parameters
    ----------
    prefix : str
        The names' common start, without the last dot (``"charts"``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.components.charts.bar is svg.components.charts.Bar is svg.charts.Bar
    True
    >>> "Bar" in dir(svg.components.charts)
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
    """A component by name (``svg.components.star``), by class name (``svg.components.Star``), or the group
    under a dotted prefix (``svg.components.charts``)."""
    if name.startswith("_"):
        raise AttributeError(name)
    return _resolve("", name)


def __dir__() -> builtins.list[str]:
    return sorted({*__all__, *_listing("")})
