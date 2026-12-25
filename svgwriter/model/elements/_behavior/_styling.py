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
    from ....types import RoleLike, StyleLike
    from ...theme.theme import Theme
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
    def as_role(self, *roles: RoleLike) -> Self:
        """Mark this element with theme roles; the document's theme styles it through CSS classes.

        An element's own presentation values always beat its role, whichever comes first: attributes
        already set move into the inline ``style`` (CSS rules otherwise override attributes), and ones set
        later with ``set``, ``update`` or assignment (``el.fill = ...``) go there too. Only fallbacks that
        library builders write as plain attributes, for viewers without the theme sheet, give way to the role.

        The role a shape builder gives (``"box"`` of ``svg.paths.rounded_rect``, ``"line"`` of
        ``svg.paths.wave``, with its ``fill="none"``) is a default: the first ``as_role`` replaces it, and
        the paint that came with it, so the shape looks like the new role. Roles you give add up.

        Parameters
        ----------
        *roles : str or Role
            Role names such as ``"box"``, ``"title"`` or ``"arrow.head"``, or roles read from a theme
            (``theme.roles.arrow.head``, a :class:`~svgwriter.model.theme.Role`). A role stands for its name:
            the element follows the theme in effect for it, whichever theme the role was read from.

        Raises
        ------
        ThemeError
            If a role name is malformed, a role is a group of roles, or the theme already known (a theme
            chosen for the element's document, else an active ``with theme:`` block) has no such role.
            Otherwise an unknown role is reported when the document is written.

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
        >>> wave = svg.paths.wave(0, 0, 40, amplitude=4, wavelength=20)
        >>> wave.classes, wave.get("fill")
        (['role-line'], 'none')
        >>> filled = wave.clone().as_role("box")
        >>> filled.classes, filled.get("fill")
        (['role-box'], None)
        >>> doc = svg.Document(10, 10, color_scheme="dark")
        >>> doc += box
        >>> ".role-box" in doc.to_string()
        True
        >>> svg.circle(0, 0, 4).as_role(svg.themes.default.roles.arrow.head).classes
        ['role-arrow-head']
        """
        from ...._internal._roles import drop_default_role
        from ...theme.roles import as_role_name
        from ...theme.theme import Theme, check_roles

        given = [as_role_name(role) for role in roles]
        names = [Theme.class_name(role) for role in given]
        check_roles(self, given)
        drop_default_role(self)  # type: ignore[arg-type]
        if isinstance(self, PresentationMethods):
            self.inline_style()
        self.add_class(*names)
        return self

    @property
    def theme(self) -> Theme | None:
        """The theme this element and everything inside it are drawn in, or None to follow the theme around it.

        Assign a :class:`~svgwriter.Theme` or a registered name. Roles inside take this theme's styles (a role it
        lacks keeps the document theme's), unstyled content draws in its foreground instead of black, and
        components and layouts inside take the sizes and fonts they leave at None from it. Scopes nest: the
        nearest one wins. Every output follows it: SVG, the attributes written for notebook viewers,
        images, PDF and office formats, and the file opens with it again.

        See Also
        --------
        color_scheme : Shows the subtree in one side (light or dark) of the theme in effect.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 60)
        >>> card = doc.group(svg.rect(0, 0, 200, 60).as_role("background"), svg.text("Night", x=10, y=36))
        >>> card.theme = "dracula"
        >>> card.theme.name
        'dracula'
        >>> ".theme-dracula.theme-dracula.role-background { fill:#282a36" in doc.to_string()
        True
        """
        from ...theme.scopes import element_theme

        return element_theme(self)

    @theme.setter
    def theme(self, value: Theme | str | None) -> None:
        from ...theme.scopes import set_theme

        set_theme(self, value)

    @property
    def color_scheme(self) -> str:
        """Which side of the theme in effect this element and everything inside it show: ``"light"`` or ``"dark"``.

        ``"auto"`` (the default) follows what is around it: the enclosing scope, else the document's
        :attr:`~svgwriter.Document.color_scheme`. A side is :meth:`Theme.side <svgwriter.Theme.side>`: a theme's
        :attr:`~svgwriter.Theme.dark` (or :attr:`~svgwriter.Theme.light`) side, the theme itself when it already is
        that side, else ``default``'s side (``paper`` shows Noir, ``dracula`` Alucard). Together with :attr:`theme`,
        the theme comes from the nearest scope that sets one and the side from the nearest that sets one.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 60)
        >>> panel = doc.group(svg.rect(0, 0, 200, 60).as_role("surface"), color_scheme="dark")
        >>> panel.color_scheme
        'dark'
        >>> ".theme-default-dark.theme-default-dark.role-surface { fill:#1f2937" in doc.to_string()
        True
        """
        from ...._internal._constants import SCOPE_SCHEME_KEY

        return str(self.attributes.get(SCOPE_SCHEME_KEY, "auto"))

    @color_scheme.setter
    def color_scheme(self, value: str | None) -> None:
        from ...theme.scopes import set_scheme

        set_scheme(self, value)

    @property
    def shown_theme(self) -> Theme:
        """The theme side this element is drawn in, after every scope around it and the document.

        The theme comes from the nearest element (this one included) that sets :attr:`theme`, else the
        document's :attr:`~svgwriter.Document.theme`, else the theme in effect (:meth:`Theme.current
        <svgwriter.Theme.current>`); the side from the nearest :attr:`color_scheme`, else the document's. A
        side that follows the viewer (``"auto"``) gives the light side, as images and PDF show it.

        See Also
        --------
        theme : The theme this element sets for its subtree, or None.
        color_scheme : The side this element sets for its subtree.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 60, theme="paper")
        >>> panel = doc.group(color_scheme="dark")
        >>> label = panel.add(svg.text("Night", x=10, y=36))
        >>> label.theme is None, label.shown_theme.label, doc.root.shown_theme.label
        (True, 'Noir', 'Paper')
        >>> panel.theme = "dracula"
        >>> label.shown_theme.label
        'Dracula'
        """
        from ...theme.scopes import drawn_side

        return drawn_side(self)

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
