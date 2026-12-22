"""
Document theme: the theme in use and the output preparation that applies it.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING

from .._internal._follow import holding
from .._internal._hover import hover_sheet
from .._internal._ink import default_ink
from .._internal._typography._default_family import default_family
from .._internal._typography._embedded import document_fonts
from ..model.attributes.rules import set_class_rules
from ..model.elements.core import follow_strokes, refresh_shared

if TYPE_CHECKING:
    from contextlib import AbstractContextManager

    from ..model.elements.structure import Svg
    from ..model.theme.theme import Theme


class Theming:
    """The document theme; mixed into :class:`~svgwriter.Document`."""

    root: Svg

    if TYPE_CHECKING:
        def _sized(self) -> AbstractContextManager[None]: ...

    @property
    def theme(self) -> Theme:
        """The theme that styles elements marked with ``as_role``; assign a theme or a registered name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> doc.theme.name
        'light'
        >>> doc.theme = "dark"
        >>> doc.theme.name
        'dark'
        """
        return self._theme

    @theme.setter
    def theme(self, value: Theme | str) -> None:
        from ..model.theme.sheet import role_rules
        from ..model.theme.theme import Theme, set_document_theme

        self._theme = Theme.of(value)
        set_class_rules(self.root, role_rules(self._theme))  # type: ignore[attr-defined]
        set_document_theme(self.root, self._theme)  # type: ignore[attr-defined]

    @property
    def color_scheme(self) -> str:
        """Which side of the theme (see :meth:`Theme.side <svgwriter.Theme.side>`) the output shows.

        ``"auto"`` (the default) shows the theme; a theme paired with a :attr:`~svgwriter.Theme.dark` one lets
        SVG and HTML follow the viewer's light or dark setting, while formats with one look (PNG, PDF, Office,
        ...) show the light side. ``"light"`` or ``"dark"`` shows that side everywhere: the paired theme, or for
        a theme without a pairing its counterpart (``light`` and ``dark``, ``paper`` and ``noir``, ...).
        Elements choose for their own content with :attr:`Element.color_scheme <svgwriter.Element.color_scheme>`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(20, 20, theme=svg.themes.get("light").replace(dark="dark"))
        >>> _ = doc.circle(10, 10, 5).as_role("shape")
        >>> "prefers-color-scheme" in doc.to_string()
        True
        >>> doc.color_scheme = "dark"
        >>> "prefers-color-scheme" in doc.to_string(), "#99f6e4" in doc.to_string()
        (False, True)
        """
        return self.__dict__.get("_color_scheme", "auto")  # type: ignore[no-any-return]

    @color_scheme.setter
    def color_scheme(self, value: str) -> None:
        from ..model.theme.sheet import check_color_scheme

        self.__dict__["_color_scheme"] = check_color_scheme(value)

    @contextmanager
    def _prepared(self) -> Generator[None, None, None]:
        from ..model.layout import settle
        from ..model.theme.sheet import applied, role_rules

        with holding(self.root):
            refresh_shared(self.root)
            follow_strokes(self.root)
            scheme = self.color_scheme
            shown = self._theme if scheme == "auto" else self._theme.side(scheme)
            if shown is not self._theme:
                set_class_rules(self.root, role_rules(shown))  # type: ignore[attr-defined]
            try:
                with (document_fonts(self.root), default_ink(self.root, shown), applied(self._theme, self.root, scheme),
                      default_family(self.root), hover_sheet(self.root, shown)):
                    settle(self.root)
                    with self._sized():
                        yield
            finally:
                if shown is not self._theme:
                    set_class_rules(self.root, role_rules(self._theme))  # type: ignore[attr-defined]
