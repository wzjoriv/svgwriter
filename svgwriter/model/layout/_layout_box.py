"""
A layout's box: the rect behind its children, drawn from `fill`, `stroke` and `shadow` or by styling it directly.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, TypeGuard

from ..._internal._constants import ANIMATION_TAGS, ELEVATION_ROLES, ROLE_CLASS_PREFIX
from ..._internal._theme_frames import BOX_THEME, THEMED
from ..elements import Path, Rect
from ..elements.core import Element
from ..pathdata.data import BBox
from ._constants import GEOMETRY
from ._corners import border_outline, box_outline, corner_radii, is_per_corner, is_per_side, radii
from ._lengths import Edges, edges, user_scale
from ._measure import _child_bbox, move, resize

if TYPE_CHECKING:
    from ...types import PaddingLike, RadiusLike, RoleLike
    from ..theme.theme import Theme
from ._layout_size import LayoutSizing

__all__ = ['BOX_MAKERS', 'BOX_PAINTS', 'LayoutBox', 'check_radius', 'check_shadow', 'check_widths', 'paints', 'single_length',
           'style_border', 'style_box']


class LayoutBox(LayoutSizing):
    """The box of :class:`Layout` and its parameters."""

    @property
    def box(self) -> Rect | Path:
        """The rect behind the children, sized to the layout and drawn first.

        `fill`, `stroke` or `shadow` draw it (`stroke_width` and `corner_radius` only style it), and so does
        styling it directly: a fill or stroke other than ``none``, a filter or a class on it
        (``card.box.fill = "#eef"``). It is a plain :class:`~svgwriter.Rect` (a :class:`~svgwriter.Path`
        while `corner_radius` differs between corners) and never a layout slot: set anything the box
        parameters do not cover on it (``card.box.stroke_dasharray = "4 2"``, ``card.box.effect.glass()``)
        and it stays, since arranging only sets its ``x``, ``y``, ``width``, ``height`` and ``rx`` (or ``d``),
        and a box parameter only rewrites what it styles.

        The box is there when nothing draws it too, as the layout's box: it covers the layout, but it is not
        among the children and not saved (:attr:`has_box` is False); what is set on it shows once it is drawn.

        See Also
        --------
        has_box : Whether the box is drawn.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 30, 10), padding=5)
        >>> card.has_box, card.box.bbox
        (False, BBox(x=0.0, y=0.0, width=40.0, height=20.0))
        >>> card.box.fill = "#eef"
        >>> card.has_box, card.children[0] is card.box
        (True, True)
        >>> card.box.fill = None
        >>> card.fill = "surface"
        >>> card.box.classes
        ['role-surface']
        """
        shape = self._box_child
        if shape is None:
            shape = self._shape_box()
        self._place_box()
        if shape.parent is not self:
            self.settle()  # type: ignore[attr-defined]
        return shape

    @property
    def has_box(self) -> bool:
        """Whether the layout's :attr:`box` is drawn (and saved).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.VStack(svg.text("Hi")).has_box, svg.VStack(svg.text("Hi"), fill="surface").has_box
        (False, True)
        """
        self._place_box()
        return self._drawn_box is not None

    @property
    def _drawn_box(self) -> Rect | Path | None:
        """The :attr:`box` when it is drawn (one of the children); None otherwise."""
        child = self._box_child
        return child if child is not None and child.parent is self else None

    @property
    def _border(self) -> Path | None:
        """The path drawing a stroke whose width differs between sides; None otherwise."""
        child = self._border_child
        return child if child is not None and child.parent is self else None

    def _is_frame(self, child: object) -> bool:
        """Whether *child* is the layout's own box or border rather than content."""
        return child is not None and (child is self._box_child or child is self._border_child)

    def _takes_slot(self, child: object) -> TypeGuard[Element]:
        """Whether *child* is laid out: content other than an animation of the layout."""
        return isinstance(child, Element) and not self._is_frame(child) and child.tag not in ANIMATION_TAGS

    def _wants_box(self, shape: Element) -> bool:
        """Whether the box *shape* is drawn: a box parameter makes it, or it paints of its own."""
        return any(name in self._box_options for name in BOX_MAKERS) or paints(shape)

    def _place_box(self) -> None:
        """Put the :attr:`box` among the children when it is drawn, and take it out when it is not."""
        shape = self._box_child
        if shape is None:
            return
        drawn = shape.parent is self
        if self._wants_box(shape) == drawn:
            return
        if drawn:
            self.remove(shape)
        else:
            self.insert(0, shape)

    def _build_box(self) -> None:
        """Restyle the :attr:`box` for the box parameters, made now when one draws it (else on first use)."""
        if self._box_child is not None or any(name in self._box_options for name in BOX_MAKERS):
            self._shape_box()

    def _shape_box(self) -> Rect | Path:
        """Make or restyle the :attr:`box` for the box parameters and draw it or not, keeping its other attributes."""
        options = self._box_options
        shape = self._box_child
        kind = Path if is_per_corner(options.get("corner_radius")) else Rect
        if shape is None:
            shape = Rect(0, 0, 1, 1) if kind is Rect else Path("M0 0Z")
            self._box_child = shape
        elif type(shape) is not kind:
            shape = self._reshape_box(shape, kind)
        theme = self._paint_theme()
        self._style_box(shape, theme)
        self._place_box()
        self._build_border(theme)
        return shape

    def _style_box(self, shape: Rect | Path, theme: Theme) -> None:
        """Give *shape* the look of the box parameters, keeping what was set on it that this restyling leaves as it was."""
        before = self._box_styled
        edited = _look(shape)
        style_box(shape, self._box_options, theme)
        styled = _look(shape)
        self._box_styled = styled
        if before is None:
            return
        for key in edited.keys() | before.keys():
            value = edited.get(key, _UNSET)
            if value != before.get(key, _UNSET) and styled.get(key, _UNSET) == before.get(key, _UNSET):
                if value is _UNSET:
                    shape.attributes.pop(key, None)
                else:
                    shape.attributes[key] = value

    def _paint_theme(self) -> Theme:
        """The theme the box paints come from (:func:`~svgwriter.model.theme.theme.theme_for` the layout).

        When the stroke names a palette color or role, the layout remembers the theme, so the box is painted
        again when the theme in effect for it changes.
        """
        from ..theme.theme import theme_for

        theme = theme_for(self)
        stroke = self._box_options.get("stroke")
        if _names_paint(stroke, theme):
            if _named_stroke(stroke, theme) is None and self.root.tag == "svg":
                from ..._internal._messages import suggest
                from ...errors import ThemeError

                raise ThemeError(f"box stroke {stroke!r} is not a color, nor a palette color or role of theme "
                                 f"{theme.name!r}{suggest(stroke, [*theme.palette, *theme.roles])}")
            vars(self)[BOX_THEME] = theme
            THEMED[0] = True
        else:
            vars(self).pop(BOX_THEME, None)
        return theme

    def _follow_box(self, theme: Theme) -> None:
        """Paint the box again in *theme* if it was painted from another one, unless its stroke was edited by hand."""
        painted = vars(self).get(BOX_THEME)
        if painted is None or painted is theme or painted == theme:
            return
        border = self._border
        shape = border if border is not None else self._drawn_box
        if shape is not None:
            probe = Path("M0 0Z")
            if border is not None:
                style_border(probe, self._box_options, painted)
                key = "fill"
            else:
                probe.stroke = _stroke_paint(self._box_options, painted)
                key = "stroke"
            if str(getattr(probe, key)) != str(getattr(shape, key)):
                return
        self._build_box()

    def _reshape_box(self, shape: Rect | Path, kind: type[Rect | Path]) -> Rect | Path:
        """Put a *kind* box in place of *shape*, keeping every attribute but its geometry."""
        fresh = Rect(0, 0, 1, 1) if kind is Rect else Path("M0 0Z")
        for key, value in shape.attributes.items():
            if key not in BOX_GEOMETRY:
                fresh.attributes[key] = value
        index = next((i for i, child in enumerate(self.children) if child is shape), None)
        if index is not None:
            self.remove(shape)
        self._box_child = fresh
        if index is not None:
            self.insert(index, fresh)
        return fresh

    def _build_border(self, theme: Theme) -> None:
        options = self._box_options
        border = self._border
        if options.get("stroke") is None or not is_per_side(options.get("stroke_width")):
            if border is not None:
                self.remove(border)
            self._border_child = None
            return
        if border is None:
            border = Path("M0 0Z")
            self._border_child = border
            index = next(i for i, child in enumerate(self.children) if child is self._box_child)
            self.insert(index + 1, border)
        style_border(border, options, theme)

    def _set_box(self, name: str, value: Any) -> None:
        from ..theme.roles import as_role_name

        value = as_role_name(value)
        box = {key: item for key, item in self._box_options.items() if key != name}
        if value is not None:
            box[name] = value
        self._box_options = box  # type: ignore[misc]
        self._build_box()

    @property
    def _box_fill(self) -> Any:
        return self._box_options.get("fill")

    @property
    def _box_stroke(self) -> Any:
        return self._box_options.get("stroke")

    @property
    def _box_stroke_width(self) -> Any:
        return self._box_options.get("stroke_width")

    @property
    def fill(self) -> Any:  # type: ignore[override]
        """Fill of the layout's :attr:`box`: a role name, color or paint, or None; a role read from a theme
        (``theme.roles.surface``) is kept as its name.

        A :class:`~svgwriter.TextBlock`'s text color is its ``text_fill``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 10, 10), padding=2)
        >>> card.fill = "white"
        >>> str(card.box.fill), card.box.bbox.width
        ('white', 14.0)
        """
        return self._box_options.get("fill")

    @fill.setter
    def fill(self, value: Any) -> None:
        self._set_box("fill", value)

    @property
    def stroke(self) -> Any:  # type: ignore[override]
        """Outline of the layout's :attr:`box`, or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 10, 10), stroke="#ddd")
        >>> str(card.box.stroke), str(card.box.fill)
        ('#dddddd', 'none')
        """
        return self._box_options.get("stroke")

    @stroke.setter
    def stroke(self, value: Any) -> None:
        self._set_box("stroke", value)

    @property
    def stroke_width(self) -> Any:  # type: ignore[override]
        """Outline width of the layout's :attr:`box`, or None.

        One length strokes every side alike; a CSS-style sequence of two (vertical, horizontal) or
        four (top, right, bottom, left) gives each side its own width, drawn as a filled border path
        centered on the edge like a stroke (``(0, 0, 2, 0)`` underlines the box).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.VStack(svg.rect(0, 0, 10, 10), stroke="black", stroke_width=2).box.stroke_width
        2.0
        >>> tab = svg.VStack(svg.rect(0, 0, 10, 10), stroke="black", stroke_width=(0, 0, 2, 0))
        >>> [part for part in tab.parts], str(tab.parts.border.fill)
        (['box', 'border'], 'black')
        """
        return self._box_options.get("stroke_width")

    @stroke_width.setter
    def stroke_width(self, value: PaddingLike | None) -> None:
        self._set_box("stroke_width", check_widths(value))

    @property
    def corner_radius(self) -> RadiusLike | None:
        """Corner radius of the layout's :attr:`box`, or None (square, or the radius of the `shadow` role).

        One length rounds every corner; four lengths round the top-left, top-right, bottom-right and
        bottom-left corners in turn (``(8, 8, 0, 0)`` rounds the top only), and make the box a path.
        Radii too large for a side shrink together, as in CSS.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 30, 10), padding=5, fill="surface", corner_radius=6)
        >>> card.box.rx
        6.0
        >>> card.corner_radius = (6, 6, 0, 0)
        >>> card.box.tag, card.box.bbox
        ('path', BBox(x=0.0, y=0.0, width=40.0, height=20.0))
        """
        return self._box_options.get("corner_radius")

    @corner_radius.setter
    def corner_radius(self, value: RadiusLike | None) -> None:
        self._set_box("corner_radius", check_radius(value))

    @property
    def shadow(self) -> str | None:
        """Elevation of the layout's :attr:`box`: ``"card"``, ``"raised"``, ``"overlay"`` or None.

        The theme's role of that name gives the shadow, so a theme change restyles it.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.text("Hi"), padding=8, shadow="raised")
        >>> card.box.classes
        ['role-raised']
        """
        return self._box_options.get("shadow")  # type: ignore[no-any-return]

    @shadow.setter
    def shadow(self, value: RoleLike | None) -> None:
        from ..theme.roles import as_role_name

        self._set_box("shadow", check_shadow(as_role_name(value)))

    def _clip_to_box(self) -> None:
        width, height = self._size
        box = self._clip_box
        region = self.clip_region
        if box is None or region is None or not any(child is box for child in region.children):
            box = Rect(0, 0, width, height)
            self._clip_box = box
            self.clip(box)
            return
        for name, value in (("width", width), ("height", height)):
            if box.attributes.get(name) != value:
                box.attributes[name] = value

    def _edges(self) -> Edges:
        """The padding in user units (for exporters that write it as their own insets)."""
        return edges(self._padding, user_scale(self))

    def _fit_box(self, shape: Rect | Path) -> None:
        width, height = self._size
        corners = radii(self._box_options.get("corner_radius"), self._scale)
        if isinstance(shape, Rect):
            box = _child_bbox(shape, GEOMETRY)
            if box is not None:
                resize(shape, box, width, height)
                move(shape, BBox(box.x, box.y, width, height), 0.0, 0.0)
        else:
            _set_d(shape, box_outline(width, height, corners))
        border = self._border
        if border is not None:
            sides = edges(self._box_options["stroke_width"], self._scale)
            _set_d(border, border_outline(width, height, corners, sides))


BOX_MAKERS = ("fill", "stroke", "shadow")
"""The box parameters that draw a :attr:`Layout.box` (`stroke_width` and `corner_radius` only style it)."""
BOX_GEOMETRY = frozenset({"x", "y", "width", "height", "rx", "ry", "d"})
"""The attributes giving the box its shape, dropped when it turns from a rect into a path or back."""
BOX_PAINTS = ("fill", "stroke", "filter")
"""The attributes that draw a :attr:`Layout.box` set on it directly, when they are not ``none``; so does a class."""


def _is_color(value: str, theme: Theme) -> bool:
    """Whether a box paint string is a color rather than a role of *theme*; a role wins over a CSS system color."""
    from ..color.color import SYSTEM_COLORS, parse_color

    if value.lower() in SYSTEM_COLORS and value in theme.roles:
        return False
    try:
        parse_color(value)
    except ValueError:
        return False
    return True


def check_shadow(value: str | None) -> str | None:
    """Return *value* if it is an elevation role name or None, else raise ValueError naming them."""
    from ._stack import check_choice

    return None if value is None else check_choice(value, tuple(ELEVATION_ROLES), "shadow")


def _is_sequence(value: Any) -> bool:
    return not isinstance(value, str) and isinstance(value, Sequence)


def check_radius(value: RadiusLike | None) -> RadiusLike | None:
    """Return a box radius as one length or a tuple of four, raising ValueError for any other count."""
    if value is None:
        return None
    corners = corner_radii(value)
    return corners if _is_sequence(value) else value


def check_widths(value: PaddingLike | None) -> PaddingLike | None:
    """Return a box stroke width as one length or a tuple per side, raising ValueError for a bad count."""
    if value is None:
        return None
    edges(value)
    return tuple(value) if _is_sequence(value) else value  # type: ignore[arg-type]


def paints(shape: Element) -> bool:
    """Whether *shape* paints of its own: a fill, stroke or filter other than ``none``, or a class.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._layout_box import paints
    >>> paints(svg.rect(0, 0, 4, 4, fill="none", stroke_dasharray="2 1")), paints(svg.rect(0, 0, 4, 4, fill="red"))
    (False, True)
    """
    if shape.attributes.get("class"):
        return True
    style = shape.style
    for key in BOX_PAINTS:
        value = style.get(key, shape.attributes.get(key))
        if value is not None and str(value).strip() != "none":
            return True
    return False


_ARRANGED = frozenset({"x", "y", "width", "height", "d"})
"""The box attributes arranging sets, left out of what styling compares."""
_UNSET = object()


def _look(shape: Element) -> dict[str, Any]:
    """The attributes of a box *shape* that styling sets or keeps: all but those arranging sets."""
    return {key: value for key, value in shape.attributes.items() if key not in _ARRANGED}


def _set_d(path: Element, d: str) -> None:
    if path.attributes.get("d") != d:
        path.attributes["d"] = d


def single_length(value: Any) -> Any:
    """A uniform sequence of lengths as its first length; anything else unchanged."""
    return value[0] if _is_sequence(value) else value


def _names_paint(stroke: Any, theme: Theme) -> TypeGuard[str]:
    """Whether a box *stroke* is a palette color or role name, read from *theme*."""
    return isinstance(stroke, str) and not stroke.startswith("url(") and not _is_color(stroke, theme)


def _stroke_paint(options: dict[str, Any], theme: Theme) -> Any:
    """The box stroke, with a palette color name or a role name read as that color or the role's stroke in *theme*.

    A name *theme* doesn't know gives None: the box waits for the theme of the document it joins.
    """
    stroke = options.get("stroke")
    if not _names_paint(stroke, theme):
        return stroke
    return _named_stroke(stroke, theme)


def _named_stroke(name: str, theme: Theme) -> Any:
    """The palette color *name*, else the stroke of the role *name*, in *theme*; None when it is neither."""
    if name in theme.palette:
        return theme.palette[name]
    return theme._style_texts().get(name, {}).get("stroke")


def style_border(path: Path, options: dict[str, Any], theme: Theme) -> None:
    """Paint *path*, a box border with a width per side, in the stroke paint of the box *options* in *theme*."""
    path.fill = _stroke_paint(options, theme)
    path.stroke = "none"


def style_box(rect: Rect | Path, options: dict[str, Any], theme: Theme) -> None:
    """Give *rect* the roles, paints and corner radius of the box *options*, leaving its other attributes alone.

    Palette color and role names in the stroke are read from *theme*.
    """
    fill, shadow = options.get("fill"), options.get("shadow")
    role = fill if isinstance(fill, str) and not _is_color(fill, theme) else None
    kept = [name for name in rect.classes if not name.startswith(ROLE_CLASS_PREFIX)]
    if kept:
        rect.attributes["class"] = " ".join(kept)
    else:
        rect.attributes.pop("class", None)
    roles = [name for name in (shadow, role) if name is not None]
    if roles:
        rect.as_role(*roles)
    rect.fill = None if roles and (role is not None or fill is None) else ("none" if fill is None else fill)
    width = options.get("stroke_width")
    if is_per_side(width):
        rect.stroke = "none" if options.get("stroke") is not None else None
        rect.stroke_width = None
    else:
        rect.stroke = _stroke_paint(options, theme)
        rect.stroke_width = single_length(width)
    if isinstance(rect, Rect):
        rect.rx = single_length(options.get("corner_radius"))
    else:
        rect.attributes.pop("rx", None)
