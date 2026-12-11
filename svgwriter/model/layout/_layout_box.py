"""
A layout's box: the rect behind its children, drawn from `fill`, `stroke`, `radius` and `shadow`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..._internal._constants import ELEVATION_ROLES
from ..elements import Rect
from ..pathdata.data import BBox
from ._constants import GEOMETRY
from ._lengths import Edges, edges, user_scale
from ._measure import _child_bbox, move, resize

if TYPE_CHECKING:
    from ...types import LayoutLength
from ._layout_size import LayoutSizing

__all__ = ['BOX_MAKERS', 'LayoutBox', 'check_shadow', 'style_box']


class LayoutBox(LayoutSizing):
    """The box of :class:`Layout` and its parameters."""

    @property
    def box(self) -> Rect | None:
        """The rect behind the children, sized to the layout and drawn first; None until a box parameter makes one.

        `fill`, `stroke` or `shadow` make it (`stroke_width` and `radius` only style it). It is a plain
        :class:`~svgwriter.Rect` and never a layout slot: set anything the box parameters do not cover
        on it (``card.box.stroke_dasharray = "4 2"``, ``card.box.effect.glass()``) and it stays, since
        arranging only sets its ``x``, ``y``, ``width``, ``height`` and ``rx``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 30, 10), padding=5)
        >>> card.box is None
        True
        >>> card.fill = "#eef"
        >>> card.box.bbox, str(card.box.fill)
        (BBox(x=0.0, y=0.0, width=40.0, height=20.0), '#eeeeff')
        """
        child = self._box_child
        return child if child is not None and child.parent is self else None

    def _build_box(self) -> None:
        """Make, restyle or remove the :attr:`box` for the box parameters; a kept rect keeps its other attributes."""
        options = self._box_options
        rect = self.box
        if not any(name in options for name in BOX_MAKERS):
            if rect is not None:
                self.remove(rect)
            self._box_child = None
            return
        if rect is None:
            rect = Rect(0, 0, 1, 1)
            self._box_child = rect
            self.insert(0, rect)
        style_box(rect, options)

    def _set_box(self, name: str, value: Any) -> None:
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
        """Fill of the layout's :attr:`box`: a role name, colour or paint, or None.

        A :class:`~svgwriter.TextBlock`'s text colour is its ``text_fill``.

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

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.VStack(svg.rect(0, 0, 10, 10), stroke="black", stroke_width=2).box.stroke_width
        2.0
        """
        return self._box_options.get("stroke_width")

    @stroke_width.setter
    def stroke_width(self, value: Any) -> None:
        self._set_box("stroke_width", value)

    @property
    def radius(self) -> LayoutLength | None:
        """Corner radius of the layout's :attr:`box`, or None (square, or the radius of the `shadow` role).

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 30, 10), padding=5, fill="surface", radius=6)
        >>> card.box.rx
        6.0
        """
        return self._box_options.get("radius")

    @radius.setter
    def radius(self, value: LayoutLength | None) -> None:
        self._set_box("radius", value)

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
    def shadow(self, value: str | None) -> None:
        self._set_box("shadow", check_shadow(value))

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

    def _fit_box(self, rect: Rect) -> None:
        width, height = self._size
        box = _child_bbox(rect, GEOMETRY)
        if box is not None:
            resize(rect, box, width, height)
            move(rect, BBox(box.x, box.y, width, height), 0.0, 0.0)


BOX_MAKERS = ("fill", "stroke", "shadow")
ROLE_PREFIX = "role-"
"""The class prefix of theme roles, which the box's `fill` and `shadow` set on it."""
"""The box parameters that make a :attr:`Layout.box` (`stroke_width` and `radius` only style one)."""


def _is_color(value: str) -> bool:
    from ..color.color import parse_color

    try:
        parse_color(value)
    except ValueError:
        return False
    return True


def check_shadow(value: str | None) -> str | None:
    """Return *value* if it is an elevation role name or None, else raise ValueError naming them."""
    from ._stack import check_choice

    return None if value is None else check_choice(value, tuple(ELEVATION_ROLES), "shadow")


def style_box(rect: Rect, options: dict[str, Any]) -> None:
    """Give *rect* the roles, paints and radius of the box *options*, leaving its other attributes alone."""
    fill, shadow = options.get("fill"), options.get("shadow")
    role = fill if isinstance(fill, str) and not _is_color(fill) else None
    kept = [name for name in rect.classes if not name.startswith(ROLE_PREFIX)]
    if kept:
        rect.attributes["class"] = " ".join(kept)
    else:
        rect.attributes.pop("class", None)
    roles = [name for name in (shadow, role) if name is not None]
    if roles:
        rect.as_role(*roles)
    rect.fill = None if roles and (role is not None or fill is None) else ("none" if fill is None else fill)
    rect.stroke = options.get("stroke")
    rect.stroke_width = options.get("stroke_width")
    rect.rx = options.get("radius")
