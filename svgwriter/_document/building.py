"""
Building a document: the insertion point, ``<defs>``, adding, defining and nesting elements.
"""

from __future__ import annotations

from collections.abc import Generator, Iterable
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, TypeVar, overload

from .._internal._tree import attach_cursor
from ..model.elements.core import Element, foreign_definition, share_definition
from ..model.elements.structure import Desc, Title
from ._constants import HEADING_LEVELS
from .ingest import SupportsSVG, to_element

if TYPE_CHECKING:
    from .._internal._typing import Stack
    from ..model.attributes.style import StyleSheet
    from ..model.elements.structure import Defs, Group, StyleTag, Svg
    from ..model.elements.text import Text

__all__ = ["Building"]

E = TypeVar("E", bound=Element)


class Building:
    """The insertion point and the ways to add elements; mixed into :class:`~svgwriter.Document`."""

    root: Svg
    _stack: Stack[Element]

    @property
    def current(self) -> Element:
        """Where :meth:`add` inserts: the innermost open container.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> doc.current is doc.root
        True
        >>> with doc.group() as g:
        ...     print(doc.current is g)
        True
        """
        return self._stack.peek()

    @property
    def defs(self) -> Defs:
        """The root ``<defs>``, created on first use; ``doc.defs += x`` adds to it.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> doc.defs += svg.Rect(0, 0, 1, 1, id="cell")
        >>> doc.defs.tag, len(doc.defs)
        ('defs', 1)
        """
        return self.root.defs

    @defs.setter
    def defs(self, value: Defs) -> None:
        if value is not self.root.defs:
            raise AttributeError("use doc.defs += element to add definitions")

    def _place(self, element: E) -> E:
        attach_cursor(element, self._stack)
        return self.current.add(element)

    def _define(self, element: E) -> E:
        element.ensure_id()
        if foreign_definition(element, self.root):
            share_definition(element, self.root)
        elif element.parent is not self.defs:
            self.defs.add(element)
        attach_cursor(element, self._stack)
        return element

    @overload
    def add(self, element: E, /) -> E: ...
    @overload
    def add(self, element: SupportsSVG, /) -> Group: ...
    @overload
    def add(self, element: object, /) -> Element: ...
    @overload
    def add(self, first: object, second: object, /, *more: object) -> list[Element]: ...
    def add(self, *elements: object) -> Element | list[Element]:
        """Add elements at the insertion point and return them.

        Python objects go through ``svg.registry.converter``: matplotlib figures and objects with
        ``_repr_svg_`` (plots, diagrams, formulas) are parsed and added as a ``<g>`` holding their
        ``<svg>``, so they can be moved and scaled like any group; graphs are drawn; PIL images, numpy
        arrays and ``_repr_png_`` objects become an ``<image>``; ``skia.Path`` becomes a ``<path>`` and
        ``skia.Picture`` its drawing. A converter of your own adds more.

        Parameters
        ----------
        *elements : Element or object
            The elements, or objects a converter reads, in order.

        Returns
        -------
        Element or list of Element
            The added element for one (a ``<g>`` when a foreign object was converted), or a list
            of the added elements for several.

        Raises
        ------
        TypeError
            If no element is given, or a ``_repr_svg_`` object returns no SVG.

        See Also
        --------
        define : Add to ``<defs>`` instead.
        add_all : Add the elements of an iterable.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> rect = doc.add(svg.Rect(0, 0, 5, 5))
        >>> rect.parent is doc.root
        True
        >>> len(doc.add(svg.circle(2, 2, 1), svg.circle(6, 6, 1)))
        2
        """
        if len(elements) == 1:
            return self._place(to_element(elements[0]))  # type: ignore[arg-type]
        if not elements:
            raise TypeError("add() needs at least one element")
        return [self._place(to_element(element)) for element in elements]  # type: ignore[arg-type]

    def add_all(self, elements: Iterable[object]) -> list[Element]:
        """Add every item of *elements* at the insertion point and return them as a list.

        Parameters
        ----------
        elements : iterable of Element or object
            The elements, in order; each goes through :meth:`add`, so foreign objects convert.

        Returns
        -------
        list of Element
            The added elements (converted ones for foreign objects).

        See Also
        --------
        add : Add one element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> len(doc.add_all([svg.circle(2, 2, 1), svg.circle(6, 6, 1)])), len(doc.root)
        (2, 2)
        """
        return [self._place(to_element(element)) for element in elements]  # type: ignore[arg-type]

    def remove(self, element: Element) -> None:
        """Take *element* out of the document, wherever it is in the tree.

        Parameters
        ----------
        element : Element
            An element in this document.

        Raises
        ------
        ValueError
            If *element* is not in this document.

        See Also
        --------
        add : Put an element in.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> dot = doc.group().circle(5, 5, 2)
        >>> doc.remove(dot)
        >>> dot.parent is None
        True
        """
        if element.root is not self.root:
            raise ValueError(f"<{element.tag}> is not in this document")
        element.remove()

    def define(self, element: E) -> E:
        """Put *element* in ``<defs>`` (giving it an id) and return it.

        Parameters
        ----------
        element : Element
            The element to define; it receives an id if it has none.

        Returns
        -------
        Element
            The same element, now inside ``<defs>``.

        See Also
        --------
        add : Add at the insertion point instead.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> cell = doc.define(svg.Rect(0, 0, 1, 1))
        >>> cell.parent is doc.defs, cell.id.startswith("rect")
        (True, True)
        """
        return self._define(element)

    def accessible_title(self, text: str) -> Title:
        """Add a ``<title>`` as the first child of the root: the name screen readers and tooltips use.

        Parameters
        ----------
        text : str
            The accessible name of the document.

        Returns
        -------
        Title
            The new element.

        See Also
        --------
        accessible_description : Add a longer description.
        title : Add a visible title instead.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> doc.accessible_title("Chart").children
        ['Chart']
        """
        return self.root.insert(0, Title(text))

    def _role_text(self, text: str, role: str, kwargs: dict[str, Any]) -> Text:
        from ..model.elements.text import Text

        return self.add(Text(text, **kwargs)).as_role(role)

    def title(self, text: str, **kwargs: Any) -> Text:
        """Add visible title text, styled by the theme's ``title`` role.

        Parameters
        ----------
        text : str
            The title.
        **kwargs
            Forwarded to :class:`~svgwriter.Text` (``x``, ``y``, ``anchor``, ...).

        Returns
        -------
        Text
            The new element, marked with the ``title`` role.

        See Also
        --------
        heading : Section headings in six sizes.
        accessible_title : The ``<title>`` element screen readers announce.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 40)
        >>> doc.title("Report", x=10, y=30).classes
        ['role-title']
        """
        return self._role_text(text, "title", kwargs)

    def heading(self, text: str, level: int = 1, **kwargs: Any) -> Text:
        """Add a heading, styled by the theme's ``heading.<level>`` role (sizes from the type scale).

        Parameters
        ----------
        text : str
            The heading.
        level : int, optional
            1 (largest) to 6 (smallest). Defaults to 1.
        **kwargs
            Forwarded to :class:`~svgwriter.Text`.

        Returns
        -------
        Text
            The new element, marked with the ``heading.<level>`` role.

        Raises
        ------
        ValueError
            If *level* is not 1 to 6.

        See Also
        --------
        title, body
        svgwriter.model.theme.Fonts : ``scale`` sets the heading sizes.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 40)
        >>> doc.heading("Results", level=2, x=10, y=30).classes
        ['role-heading-2']
        """
        if isinstance(level, bool) or not isinstance(level, int) or not 1 <= level <= HEADING_LEVELS:
            raise ValueError(f"heading level must be 1 to {HEADING_LEVELS}, got {level!r}")
        return self._role_text(text, f"heading.{level}", kwargs)

    def body(self, text: str, **kwargs: Any) -> Text:
        """Add body text, styled by the theme's ``body`` role (``fonts.scale.base`` size).

        Parameters
        ----------
        text : str
            The text.
        **kwargs
            Forwarded to :class:`~svgwriter.Text`.

        Returns
        -------
        Text
            The new element, marked with the ``body`` role.

        See Also
        --------
        title, heading

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 40)
        >>> doc.body("Sales rose.", x=10, y=20).classes
        ['role-body']
        """
        return self._role_text(text, "body", kwargs)

    def accessible_description(self, text: str) -> Desc:
        """Add a ``<desc>`` at the insertion point.

        Parameters
        ----------
        text : str
            The description.

        Returns
        -------
        Desc
            The new element.

        See Also
        --------
        accessible_title : Add a short name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> doc.accessible_description("A blue square").children
        ['A blue square']
        """
        return self.add(Desc(text))

    def add_style(self, css: str | StyleSheet = "", **kwargs: Any) -> StyleTag:
        """Add a ``<style>`` sheet near the top of the document.

        Parameters
        ----------
        css : str or StyleSheet, optional
            The stylesheet. Defaults to an empty string.
        **kwargs
            Forwarded to :class:`~svgwriter.model.elements.structure.StyleTag`.

        Returns
        -------
        StyleTag
            The new element, placed after the ``<title>`` when there is one.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> doc.add_style(".a { fill: red }").tag
        'style'
        """
        from ..model.elements.structure import StyleTag

        return self.root.insert(1 if self.root.children and isinstance(self.root.children[0], Title) else 0, StyleTag(css, **kwargs))

    @contextmanager
    def nest(self, element: E) -> Generator[E, None, None]:
        """Add *element* and make it the insertion point inside the block.

        Parameters
        ----------
        element : Element
            The container to add and open.

        Yields
        ------
        Element
            The same element.

        See Also
        --------
        add : Add without nesting.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> with doc.nest(svg.Group()) as g:
        ...     _ = doc.circle(5, 5, 2)
        >>> len(g)
        1
        """
        self.add(element)
        self._stack.push(element)
        try:
            yield element
        finally:
            self._stack.pop()
