"""
``Layout``: the base of layout groups (padding, size, the box behind them, pins, lazy arranging).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, cast

from ..._internal._component import keeps_constructor
from ..._internal._component_behavior import parts as _parts
from ..._internal._constants import ROLE_FILTER_KEY
from ..._internal._parts import SAME, unscoped
from ..elements import Group, Path, Rect
from ..elements.core import Element
from ._constants import VISUAL
from ._corners import is_per_corner
from ._layout_bounds import LayoutBounds
from ._layout_box import check_radius, check_shadow, check_widths, style_border, style_box
from ._lengths import edges
from ._pass import MADE

if TYPE_CHECKING:
    from ...types import Child, LayoutLength, PaddingLike, PaintLike, RadiusLike, RoleLike, SizingMode
    from ..theme.roles import Role

__all__ = ["Layout"]

PART_GEOMETRY = frozenset({"x", "y", "width", "height", "rx", "ry", "d", "transform"})
"""Attributes the layout sets on its parts when it arranges, so they are never recorded as edits."""
_UNSET = object()

class Layout(LayoutBounds):
    """A ``<g>`` that places its children itself: the base of every layout (:class:`VStack`, :class:`Grid`, ...).

    The layout's box starts at its local origin and is sized by its content plus padding, unless
    `width` or `height` fix it. Children are moved with transforms (and stretched children
    resized), so the output is plain SVG. Arranging is lazy: it runs when the layout or a child is
    measured and before any output, and never on attribute writes.

    A new layout subclasses it and defines :meth:`arrange`, which places the flowing children in the
    content box and returns its size; the layout adds the padding, the box (`fill`, `stroke`, `corner_radius`,
    `shadow`), size limits and pinned children (:meth:`pin`). Every subclass saves and reopens as
    itself; ``@svg.component`` also lists it.

    Parameters
    ----------
    *children : Element or drawable
        The content, in order: elements, documents and anything else :meth:`Document.add <svgwriter.Document.add>` draws.
    padding : length or sequence of lengths, optional
        Space inside the edges, like CSS: one length, ``(vertical, horizontal)`` or
        ``(top, right, bottom, left)``. Defaults to 0.
    width, height : length, optional
        Fixed outer size; None sizes the layout to its content. A percentage (``"50%"``) is a
        share of the parent layout's inner box, and fits the content while the parent itself
        sizes to its content. Defaults to None.
    min_width, max_width, min_height, max_height : length, optional
        Limits on the outer size, whether it fits the content, is fixed, grows or is stretched
        by the parent; percentages as for `width`. Defaults to None.
    aspect_ratio : float, optional
        Width divided by height: a layout given one side takes the other from it, and a layout
        fitting its content grows the short side to the ratio. Defaults to None.
    clip : bool, optional
        Clip the content to the layout's box, so nothing paints outside it and the parent
        measures the layout by its box alone. Defaults to False.
    fill : str, Role, Color or paint, optional
        Fill of the layout's :attr:`box`, the rect sized to the layout behind the children: a theme
        role, by name (``"surface"``) or read from a theme (``theme.roles.surface``), a color (``"#eef"``, ``"tomato"``, a :class:`~svgwriter.Color`)
        or a gradient or pattern. A string that parses as a color is a color; any other string is
        a role name, and so is a role that shares its name with a CSS system color (``"background"``). On a text block it paints the box; the text takes `text_fill`. Defaults to None.
    stroke : str, Role, Color or paint, optional
        Outline of the box: a color or paint, or a palette color or role (by name or as a role read from a
        theme) whose color the box takes. Defaults to None.
    stroke_width : length or sequence of lengths, optional
        Outline width of the box: one length, or a width per side like `padding` (``(0, 0, 2, 0)``
        strokes the bottom only). Defaults to None.
    corner_radius : length or sequence of four lengths, optional
        Corner radius of the box: one length, or one per corner (top left, top right, bottom right,
        bottom left). Defaults to None (square corners, or the shadow role's radius).
    shadow : {"card", "raised", "overlay"} or Role, optional
        Elevation of the box: the theme's shadow token of that level, from the role of the same name
        (soft shadows on ``default``, solid offset ones on ``brutalist``, none on ``print``). Without a
        `fill`, the box also takes that role's panel look. Defaults to None.
    sizing : {"visual", "geometry"}, optional
        The box children take up: ``"visual"`` includes what paints outside the geometry
        (stroke, markers, shadows, glows; see :attr:`~svgwriter.Rect.visual_bbox`) so effects
        keep clear of neighbors, ``"geometry"`` the bare :attr:`~svgwriter.Rect.bbox`.
        Defaults to ``"visual"``.
    parts : mapping, optional
        Attribute edits per named part (``{"box": {"fill": "red"}}``), as a saved layout records
        them; None removes the attribute. Defaults to None.
    **kwargs
        Presentation, core and other ``<g>`` attributes in Python spelling.

    Notes
    -----
    Lengths are numbers of user units, or lengths with units (``"2mm"``, ``svg.mm(2)``). In a
    document whose ``viewBox`` counts in a physical unit (``Document(size="a4")``), lengths with
    units convert to that unit, so ``gap=svg.mm(2)`` is 2 mm on paper.

    The layout order of the children (their :attr:`slots`) is kept apart from their drawing
    order: :meth:`~svgwriter.Element.to_front`, :meth:`~svgwriter.Element.swap`,
    :meth:`~svgwriter.Element.sort` and the other drawing-order methods change only which child
    paints over which, never where it sits. :meth:`move` changes the slot.

    Examples
    --------
    A layout of its own: children along a diagonal.

    >>> import svgwriter as svg
    >>> class Diagonal(svg.Layout):
    ...     def arrange(self, children, width, height):
    ...         x = y = 0.0
    ...         for child in children:
    ...             box = self.box_of(child)
    ...             self.put(child, x=x, y=y)
    ...             x, y = x + box.width, y + box.height
    ...         return x, y
    >>> Diagonal(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10), padding=2).bbox
    BBox(x=0.0, y=0.0, width=24.0, height=24.0)

    The box model on a built-in layout:

    >>> card = svg.VStack(svg.rect(0, 0, 40, 10), padding=(4, 8), fill="surface", shadow="card")
    >>> card.bbox
    BBox(x=0.0, y=0.0, width=56.0, height=18.0)

    A rounded tile; anything the box parameters do not cover goes through :attr:`box`:

    >>> tile = svg.VStack(svg.rect(0, 0, 40, 10), padding=6, fill="white", stroke="#ddd", corner_radius=8)
    >>> tile.box.stroke_dasharray = "4 2"
    >>> tile.box.rx, tile.box.bbox.width, tile.box.stroke_dasharray
    (8.0, 52.0, '4 2')
    """

    def __init__(
        self,
        *children: object,
        padding: PaddingLike = 0,
        width: LayoutLength | None = None,
        height: LayoutLength | None = None,
        min_width: LayoutLength | None = None,
        max_width: LayoutLength | None = None,
        min_height: LayoutLength | None = None,
        max_height: LayoutLength | None = None,
        aspect_ratio: float | None = None,
        clip: bool = False,
        fill: PaintLike | Role = None,
        stroke: PaintLike | Role = None,
        stroke_width: PaddingLike | None = None,
        corner_radius: RadiusLike | None = None,
        shadow: RoleLike | None = None,
        sizing: SizingMode = VISUAL,
        parts: Mapping[str, Mapping[str, Any]] | None = None,
        **kwargs: Any,
    ) -> None:
        from ..theme.roles import as_role_name

        MADE[0] = True
        self.sizing = sizing
        box: dict[str, Any] = {"fill": as_role_name(fill), "stroke": as_role_name(stroke),
                               "stroke_width": check_widths(stroke_width), "corner_radius": check_radius(corner_radius),
                               "shadow": check_shadow(as_role_name(shadow))}
        super().__init__(*cast("tuple[Child, ...]", children), **kwargs)
        edges(padding)
        self._padding = padding
        self._width = width
        self._height = height
        if min_width is not None:
            self.min_width = min_width
        if max_width is not None:
            self.max_width = max_width
        if min_height is not None:
            self.min_height = min_height
        if max_height is not None:
            self.max_height = max_height
        if aspect_ratio is not None:
            self.aspect_ratio = aspect_ratio
        if clip:
            self.clipped = True
        self._box_options = {name: value for name, value in box.items() if value is not None}  # type: ignore[misc]
        self._build_box()
        found = self._layout_parts()
        for name, change in (parts or {}).items():
            part = found.get(name)
            if part is None and name == "box":
                part = self._shape_box()
            if part is None:
                continue
            for key, value in change.items():
                if value is None:
                    part.attributes.pop(key, None)
                else:
                    part.set(key, value)
        self._place_box()

    def debug(self, *, labels: bool = True) -> Group:
        """A new overlay showing the layout's boxes: content, padding, gaps and sizes, for every layout inside.

        Each layout gets its content box (blue), padding (green), the gaps between its children
        (pink), its outline and, with `labels`, its type and size. Hovering an area in a browser
        names it. The overlay is a plain group in the layout's parent coordinates, attached nowhere:
        add it next to the layout to look, remove it (or never add it) to hide it. It is a snapshot,
        so take a new one after changes; nothing is saved with the layout.

        Parameters
        ----------
        labels : bool, optional
            Write each box's type and size, and each gap's size. Defaults to True.

        Returns
        -------
        Group
            The overlay, with class ``svgwriter-debug``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 100)
        >>> card = doc.add(svg.VStack(svg.text("Title"), svg.text("Body"), gap=6, padding=8, fill="white"))
        >>> view = doc.add(card.debug())
        >>> [area.tag for area in view[0]][:3]
        ['path', 'rect', 'rect']
        >>> view.remove()
        """
        from ._debug import overlay

        return overlay(self, labels)

    def _layout_parts(self) -> dict[str, Element]:
        """The layout's own named parts (see :attr:`parts`): its :attr:`box` while it is drawn."""
        found: dict[str, Element] = {}
        for name, part in (("box", self._drawn_box), ("border", self._border)):
            if part is not None:
                found[name] = part
        return found

    def _part_baseline(self, name: str) -> dict[str, Any]:
        """The attributes a part of the layout has as the layout styles it, before any edit."""
        from ..theme.theme import theme_for

        theme = theme_for(self)
        if name == "border":
            border = Path("M0 0Z")
            style_border(border, self._box_options, theme)
            return dict(border.attributes)
        fresh = Path("M0 0Z") if is_per_corner(self._box_options.get("corner_radius")) else Rect(0, 0, 1, 1)
        style_box(fresh, self._box_options, theme)
        return dict(fresh.attributes)

    def _part_edits(self) -> dict[str, dict[str, Any]]:
        """How the layout's parts differ from how it styles them (sizes, positions and the filters a theme's
        elevation gives them while a document is written left out), as data."""
        edits: dict[str, dict[str, Any]] = {}
        for name, part in self._layout_parts().items():
            drawn = self._part_baseline(name)
            change: dict[str, Any] = {}
            themed = part.__dict__.get(ROLE_FILTER_KEY)
            for key, value in part.attributes.items():
                if themed and key == "filter":
                    continue
                kept = unscoped(key, value, drawn)
                if key not in PART_GEOMETRY and drawn.get(key, _UNSET) != value and kept is not SAME:
                    change[key] = kept if kept is None or isinstance(kept, (str, int, float)) else str(kept)
            change.update({key: None for key in drawn if key not in part.attributes and key not in PART_GEOMETRY})
            if change:
                edits[name] = change
        return edits

    def to_params(self) -> dict[str, Any] | None:
        """The current options and children in layout order, as the constructor takes them (saved in files).

        Pins (:meth:`pin`) travel with the children.

        Returns
        -------
        dict or None
            Argument names and values, defaults left out; None for a subclass with its own constructor,
            which is saved by its own arguments.

        Examples
        --------
        >>> import svgwriter as svg
        >>> column = svg.VStack(svg.rect(0, 0, 4, 4), gap=3)
        >>> column.gap = 5
        >>> params = column.to_params()
        >>> params["gap"], len(params["children"])
        (5, 1)
        """
        if not keeps_constructor(self):
            return None
        animations = [child for child in self if not self._takes_slot(child)]
        params: dict[str, Any] = {"children": [*self.slots, *animations]} if self._takes_children else {}
        params.update(self._component_options())
        return params

    def _component_options(self) -> dict[str, Any]:
        """The layout options that differ from their defaults, by constructor argument (children left out)."""
        params: dict[str, Any] = {}
        for klass in reversed(type(self).__mro__):
            for name, (attribute, default) in klass.__dict__.get("_parameters", {}).items():
                value = getattr(self, attribute)
                if value is default or (type(value) is type(default) and value == default):
                    params.pop(name, None)
                else:
                    params[name] = value
        edits = self._part_edits()
        if edits:
            params["parts"] = edits
        return params

    parts = property(_parts, doc="""The layout's named parts: its :attr:`box` while it is drawn (a :class:`Callout` also has ``bubble`` and ``content``).

        Edits to a part are saved with the layout and kept when it arranges again.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 20, 10), padding=4, fill="surface")
        >>> card.parts.box.opacity = 0.5
        >>> list(card.parts), card.to_params()["parts"]
        (['box'], {'box': {'style': 'opacity:0.5'}})
        """)


