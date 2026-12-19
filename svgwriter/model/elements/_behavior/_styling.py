"""
Methods of the style and presentation attribute groups: classes, ``style`` and CSS round trips.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._registry import chainable
from ...._internal._typing import Self
from ...attributes.names import PRESENTATION_ATTRIBUTES
from ...attributes.style import Style

if TYPE_CHECKING:
    from ....types import StyleLike
    from .._accessors import Effects

__all__ = ["PresentationMethods", "StyleMethods"]


if TYPE_CHECKING:
    from ..core import Element as _Host
else:
    _Host = object


class PresentationMethods(_Host):
    """Presentation attributes as a dict and as CSS; mixed into :class:`~svgwriter.model.elements.PresentationAttributes`."""

    __slots__ = ()

    @property
    def presentation(self) -> dict[str, Any]:
        """Presentation attributes currently set as XML attributes.

        Returns
        -------
        dict
            Attribute values keyed by SVG name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 1, 1, fill="red").presentation
        {'fill': 'red'}
        """
        return {k: v for k, v in self.attributes.items() if k in PRESENTATION_ATTRIBUTES}

    @property
    def effect(self) -> Effects[Self]:
        """Effects for this element: paint, a filter and a small animation sized to it.

        ``el.effect.neon(color="deeppink")`` or, with the name as data, ``el.effect("neon", color="deeppink")``.
        The built-in effects are ``fire``, ``ice``, ``smoke``, ``metal``, ``wind``, ``snow``, ``neon``, ``glass``,
        ``embossed_metal``, ``sticker``, ``retro_print`` and ``spotlight_sweep``; ones registered with
        :data:`svgwriter.registry.effect` appear too, and every filter preset is an effect that sets it as the
        filter (``el.effect.glow(4)``). Each changes this element and returns it.

        Returns
        -------
        Effects
            The effects, bound to this element.

        Raises
        ------
        UnknownNameError
            From the call form, if no effect has that name; the message suggests the closest names.

        See Also
        --------
        svgwriter.library.effects : The built-in effects.
        svgwriter.CharacterRange.effect : The same for a range of a text's characters.

        Examples
        --------
        >>> import svgwriter as svg
        >>> title = svg.text("Neon", x=0, y=30, font_size=28)
        >>> title.effect("neon", color="deeppink") is title.effect.neon() is title
        True
        >>> svg.rect(0, 0, 40, 20).effect.metal(animate=False).fill.element.tag
        'linearGradient'
        """
        from .._accessors import Effects

        return Effects(self)

    @chainable
    def inline_style(self) -> Self:
        """Move presentation attributes into the ``style`` attribute.

        See Also
        --------
        expand_style : The reverse.

        Examples
        --------
        >>> import svgwriter as svg
        >>> r = svg.rect(0, 0, 1, 1, fill="red")
        >>> _ = r.inline_style()
        >>> r.has("fill"), r.style["fill"]
        (False, 'red')
        """
        style = self.style
        for name, value in self.presentation.items():
            style[name] = value
            del self.attributes[name]
        self.style = style
        return self

    @chainable
    def expand_style(self) -> Self:
        """Move presentation properties out of ``style`` into attributes.

        See Also
        --------
        inline_style : The reverse.

        Examples
        --------
        >>> import svgwriter as svg
        >>> r = svg.rect(0, 0, 1, 1, style="fill: red")
        >>> _ = r.expand_style()
        >>> r.get("fill")
        'red'
        """
        style = self.style
        for name, value in style.presentation_only().items():
            self.attributes[name] = value
            del style[name]
        self.style = style
        return self


class StyleMethods(_Host):
    """Classes and inline style; mixed into :class:`~svgwriter.model.elements.StyleAttributes`."""

    __slots__ = ()

    @property
    def classes(self) -> list[str]:
        """The class names in the ``class`` attribute.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.group(class_="a b").classes
        ['a', 'b']
        """
        return str(self.attributes.get("class", "")).split()

    @chainable
    def add_class(self, *names: str) -> Self:
        """Add class names that are not already present.

        Parameters
        ----------
        *names : str
            The class names to add.

        Examples
        --------
        >>> import svgwriter as svg
        >>> g = svg.group(class_="a")
        >>> _ = g.add_class("a", "b")
        >>> g.classes
        ['a', 'b']
        """
        merged = self.classes + [n for n in names if n not in self.classes]
        self.attributes["class"] = " ".join(merged)
        return self

    @chainable
    def as_role(self, *roles: str) -> Self:
        """Mark this element with theme roles; the document's theme styles it through CSS classes.

        An element's own presentation values always beat its role, whichever comes first: attributes
        already set move into the inline ``style`` (CSS rules otherwise override attributes), and ones set
        later with ``set``, ``update`` or assignment (``el.fill = ...``) go there too. Only fallbacks that
        library builders write as plain attributes, for viewers without the theme sheet, give way to the role.

        Parameters
        ----------
        *roles : str
            Role names such as ``"box"``, ``"title"`` or ``"arrow.head"``.

        Raises
        ------
        ThemeError
            If a role name is malformed, or the theme already known (a theme chosen for the
            element's document, else an active ``with theme:`` block) has no such role. Otherwise an
            unknown role is reported when the document is written.

        See Also
        --------
        svgwriter.Theme : Defines the role styles.

        Examples
        --------
        >>> import svgwriter as svg
        >>> box = svg.rect(0, 0, 10, 10, stroke="red").as_role("box")
        >>> box.classes, box.style["stroke"]
        (['role-box'], 'red')
        >>> box.fill = "gold"            # set after the role: still wins
        >>> box.style["fill"]
        'gold'
        >>> doc = svg.Document(10, 10, theme="dark")
        >>> doc += box
        >>> ".role-box" in doc.to_string()
        True
        """
        from ...theme.theme import Theme, check_roles

        names = [Theme.class_name(role) for role in roles]
        check_roles(self, roles)
        if isinstance(self, PresentationMethods):
            self.inline_style()
        self.add_class(*names)
        return self

    @property
    def style(self) -> Style:
        """A copy of the ``style`` attribute; assign to change it.

        Examples
        --------
        >>> import svgwriter as svg
        >>> g = svg.group(style="fill: red")
        >>> g.style["fill"]
        'red'
        """
        raw = self.attributes.get("style")
        return Style(raw) if raw is not None else Style()

    @style.setter
    def style(self, value: StyleLike | None) -> None:
        style = Style(value) if value is not None else Style()
        if style:
            self.attributes["style"] = style
        else:
            self.attributes.pop("style", None)
