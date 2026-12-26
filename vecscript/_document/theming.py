"""
Document theme: the theme in use and the output preparation that applies it.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING

from .._internal._follow import holding
from .._internal._hover import hover_sheet
from .._internal._typography._embedded import document_fonts
from ..model.attributes.rules import set_class_rules
from ..model.elements.core import follow_strokes, refresh_shared

if TYPE_CHECKING:
    from contextlib import AbstractContextManager

    from ..model.elements.structure import Svg
    from ..model.theme.theme import Theme


class Theming:
    """The document theme; mixed into :class:`~vecscript.Document`."""

    root: Svg

    if TYPE_CHECKING:
        def _sized(self) -> AbstractContextManager[None]: ...

    @property
    def theme(self) -> Theme:
        """The theme that styles elements marked with ``as_role``; assign a theme or a registered name.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(10, 10)
        >>> doc.theme.name
        'default'
        >>> doc.theme = "paper"
        >>> doc.theme.name
        'paper'
        """
        return self._theme

    @theme.setter
    def theme(self, value: Theme | str) -> None:
        from ..model.theme.sheet import role_rules
        from ..model.theme.theme import Theme, document_theme, follow_theme, set_document_theme

        self._theme = Theme.of(value)
        set_class_rules(self.root, role_rules(self._theme))  # type: ignore[attr-defined]
        same = document_theme(self.root) is self._theme  # type: ignore[attr-defined]
        set_document_theme(self.root, self._theme)  # type: ignore[attr-defined]
        if not same:
            follow_theme(self.root)  # type: ignore[attr-defined]

    @property
    def color_scheme(self) -> str | None:
        """Which side of the theme (see :meth:`Theme.side <vecscript.Theme.side>`) the output shows.

        None (the default) shows the theme as it is: ``default`` light, ``dracula`` dark. ``"light"`` or
        ``"dark"`` shows that side everywhere (``theme="paper", color_scheme="dark"`` is Noir). ``"auto"`` lets SVG
        and HTML follow the viewer's light or dark setting (and the notebook's own theme in VS Code and
        JupyterLab), while formats with one look (PNG, PDF, Office, ...) show the light side. Elements choose for
        their own content with :attr:`Element.color_scheme <vecscript.Element.color_scheme>`.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(20, 20, theme="default", color_scheme="auto")
        >>> _ = doc.circle(10, 10, 5).as_role("shape")
        >>> "prefers-color-scheme" in doc.to_string()
        True
        >>> doc.color_scheme = "dark"
        >>> "prefers-color-scheme" in doc.to_string(), "#99f6e4" in doc.to_string()
        (False, True)
        >>> vs.Document(20, 20).color_scheme is None
        True
        """
        return self.__dict__.get("_color_scheme")  # type: ignore[no-any-return]

    @color_scheme.setter
    def color_scheme(self, value: str | None) -> None:
        from ..model.theme.sheet import check_color_scheme
        from ..model.theme.theme import set_document_scheme

        self.__dict__["_color_scheme"] = check_color_scheme(value)
        set_document_scheme(self.root, self.__dict__["_color_scheme"])  # type: ignore[attr-defined]

    @contextmanager
    def _prepared(self) -> Generator[None, None, None]:
        from ..model.layout import settle
        from ..model.theme.plain import plain_fonts, plain_ink
        from ..model.theme.sheet import applied, role_rules
        from ..model.theme.theme import block_scopes

        with holding(self.root), block_scopes(self.root):  # type: ignore[arg-type]
            refresh_shared(self.root)
            follow_strokes(self.root)
            scheme = self.color_scheme
            shown = (self._theme if scheme is None else self._theme.side("light") if scheme == "auto"
                     else self._theme.side(scheme))
            if shown is not self._theme:
                set_class_rules(self.root, role_rules(shown))  # type: ignore[attr-defined]
            try:
                with (document_fonts(self.root), plain_ink(self.root, shown) as in_order,
                      applied(self._theme, self.root, scheme), hover_sheet(self.root, shown)):
                    settle(self.root)
                    in_order()
                    with plain_fonts(self.root), self._sized(), self._targeted():
                        yield
            finally:
                if shown is not self._theme:
                    set_class_rules(self.root, role_rules(self._theme))  # type: ignore[attr-defined]
