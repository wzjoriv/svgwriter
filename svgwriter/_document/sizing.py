"""
Document size: auto-size from content, ``content_bbox``, ``fit_to_content`` and the page ``background``.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING, TypeVar

from .._internal._constants import NON_CONTENT, PAGE_BACKGROUND_KEY, PAGE_BACKGROUND_ROLE, ROLE_CLASS_PREFIX
from .._internal._roles import as_role_name
from .._internal._typing import Self
from ..model.elements.core import Element
from ..model.pathdata.data import BBox

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ..model.attributes.viewbox import ViewBox
    from ..model.elements.shapes import Rect
    from ..model.elements.structure import Svg
    from ..model.theme.roles import Role
    from ..model.units.lengths import Length
    from ..types import LengthLike, PaintLike, ViewBoxLike


E = TypeVar("E", bound=Element)


class Sizing:
    """Canvas sizing; mixed into :class:`~svgwriter.Document`."""

    root: Svg
    _spare: Rect | None

    if TYPE_CHECKING:
        def __iter__(self) -> Iterator[Element]: ...

    @property
    def width(self) -> float | Length | None:
        """The canvas width: ``doc.root.width``, a number in user units or a length with its unit.

        Setting it resizes the canvas: a ``viewBox`` that matched the old size (as ``Document(w, h)`` and
        ``size=`` make it) follows, so the drawing keeps its scale and the canvas grows or shrinks; any other
        ``viewBox`` is kept, so the drawing scales. None removes the attribute.

        On a page sized in a physical unit the width is a length; ``doc.width.to("mm").value`` is the number
        of millimeters and ``doc.view_box.width`` the number of user units, while ``float(doc.width)`` is
        CSS pixels.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 50)
        >>> doc.width, doc.height
        (100.0, 50.0)
        >>> doc.width = 200
        >>> doc.root.get("width"), doc.root.view_box
        (200, ViewBox(min_x=0, min_y=0, width=200.0, height=50))
        >>> a4 = svg.Document(size="a4")
        >>> a4.width
        Length(value=210.0, unit=<Unit.MM: 'mm'>)
        >>> a4.width.to("mm").value, a4.view_box.width, round(float(a4.width), 1)
        (210.0, 210.0, 793.7)
        """
        return self.root.width

    @width.setter
    def width(self, value: LengthLike | None) -> None:
        self._resize(0, value)

    @property
    def height(self) -> float | Length | None:
        """The canvas height: ``doc.root.height``; setting it works as for :attr:`width`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 50)
        >>> doc.height = 80
        >>> doc.height, doc.view_box.height
        (80.0, 80.0)
        """
        return self.root.height

    @height.setter
    def height(self, value: LengthLike | None) -> None:
        self._resize(1, value)

    @property
    def size(self) -> tuple[float | Length | None, float | Length | None]:
        """The canvas ``(width, height)``, as ``Document(size=...)`` or ``Document(w, h)`` set it.

        Set :attr:`width` and :attr:`height` to resize.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Document(100, 50).size
        (100.0, 50.0)
        >>> svg.Document().size
        (None, None)
        """
        return self.width, self.height

    @property
    def view_box(self) -> ViewBox:
        """The area of user units the page shows, always a :class:`~svgwriter.ViewBox`.

        It is the root's ``viewBox`` when one is set; else ``(0, 0, width, height)`` in CSS pixels when the
        canvas has a size; else, on an auto-sized canvas, the content bounds the output will use. Use it to
        lay things out against the page: ``doc.view_box.width`` is a number, never None. Setting it sets the
        root's ``viewBox`` (None removes it).

        Raises
        ------
        ValueError
            When the canvas is auto-sized and has no measurable content yet.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Document(size="a4").view_box
        ViewBox(min_x=0, min_y=0, width=210.0, height=297.0)
        >>> svg.Document(100, 50).view_box.width
        100
        >>> doc = svg.Document()
        >>> _ = doc.rect(10, 10, 20, 20)
        >>> doc.view_box
        ViewBox(min_x=10.0, min_y=10.0, width=20.0, height=20.0)
        """
        from ..model.attributes.viewbox import ViewBox

        root = self.root
        if root.view_box is not None:
            return root.view_box
        width, height = root.width, root.height
        if width is not None and height is not None:
            return ViewBox(0, 0, float(width), float(height))
        box = self.content_bbox()
        if box.empty:
            raise ValueError("the canvas has no size and no content to measure yet; give the Document a "
                             "size or add content first")
        return ViewBox(box.x, box.y, box.width, box.height)

    @view_box.setter
    def view_box(self, value: ViewBoxLike | None) -> None:
        self.root.view_box = value
        self._fit_background()

    @property
    def background(self) -> Rect:
        """The rect painting the whole page under the content.

        Assign what ``Document(background=)`` takes: True for the theme's ``background`` role, another role
        (``"surface"``, ``theme.roles.surface``), a color or a paint; None or False turns it off. The rect is the first thing drawn,
        always covers :attr:`view_box` (it follows :attr:`width`, :attr:`height`, :attr:`view_box` and
        :meth:`fit_to_content`), and is page furniture rather than content: ``doc[0]``, ``len(doc)`` and
        :meth:`content_bbox` leave it out. Style it like any rect (``doc.background.rx = 12``); it is saved with
        a ``data-svgwriter-background`` attribute, so a reopened file has it again.

        The rect is there when the background is off too, as the page's box, but it is not drawn and not saved
        (:attr:`has_background` is False); what is set on it shows once a background is assigned.

        Raises
        ------
        ValueError
            On assigning a string that is neither a role of the theme nor a color.

        See Also
        --------
        has_background : Whether the background is drawn.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 100, background=True)
        >>> doc.background.classes, doc.background.bbox
        (['role-background'], BBox(x=0.0, y=0.0, width=200.0, height=100.0))
        >>> doc.width = 300
        >>> doc.background.bbox.width
        300.0
        >>> doc.background = "#fdf6e3"
        >>> str(doc.background.fill), doc.background.classes
        ('#fdf6e3', [])
        >>> doc.background = None
        >>> doc.has_background, doc.background.bottom_center
        (False, Point(x=150.0, y=100.0))
        """
        rect = self._background_rect()
        if rect is None:
            rect = self._spare_background()
        self._fit_background(rect)
        return rect

    @background.setter
    def background(self, value: bool | PaintLike | Role) -> None:
        rect = self._background_rect()
        if value is None or value is False:
            if rect is not None:
                rect.remove()
                self._spare = rect
            return
        from ..model.theme.roles import Role

        role = (PAGE_BACKGROUND_ROLE if value is True else as_role_name(value)
                if isinstance(value, Role) or self._is_role(value) else None)
        if rect is None:
            rect = self._spare_background()
            children = list(self.root)
            first = next((i for i, child in enumerate(children) if child.tag not in NON_CONTENT), len(children))
            self.root.insert(first, rect)
            self._spare = None
        kept = [name for name in rect.classes if not name.startswith(ROLE_CLASS_PREFIX)]
        if kept:
            rect.attributes["class"] = " ".join(kept)
        else:
            rect.attributes.pop("class", None)
        if role is not None:
            rect.attributes.pop("fill", None)
            rect.as_role(str(role))
        else:
            rect.set("fill", value)
        self._fit_background(rect)

    @property
    def has_background(self) -> bool:
        """Whether the page :attr:`background` is drawn (and saved).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Document(10, 10).has_background, svg.Document(10, 10, background=True).has_background
        (False, True)
        """
        return self._background_rect() is not None

    def _is_role(self, value: object) -> bool:
        """Whether a background value names a theme role rather than a paint (a role wins over a CSS name)."""
        return isinstance(value, str) and value in self.theme.roles  # type: ignore[attr-defined]

    def _background_rect(self) -> Rect | None:
        return next((child for child in self.root if PAGE_BACKGROUND_KEY in child.attributes), None)  # type: ignore[misc]

    def _spare_background(self) -> Rect:
        """The background rect kept while the background is off, made on first use."""
        from ..model.elements.shapes import Rect

        spare = getattr(self, "_spare", None)
        if spare is None:
            spare = Rect(0, 0, 0, 0)
            spare.set(PAGE_BACKGROUND_KEY, "true")
            self._spare = spare
        return spare

    def _fit_background(self, rect: Rect | None = None) -> None:
        """Make the background rect (*rect*, else the drawn one) cover the page again, when the page has a size."""
        if rect is None:
            rect = self._background_rect()
        if rect is None:
            return
        try:
            box = self.view_box
        except ValueError:
            return
        sides = {"x": box.min_x, "y": box.min_y, "width": box.width, "height": box.height}
        if any(rect.get(name) != value for name, value in sides.items()):
            rect.update(**sides)

    def _resize(self, side: int, value: LengthLike | None) -> None:
        """Set the width (*side* 0) or height (1), moving a ``viewBox`` side that matched the old size."""
        from ..model.attributes.viewbox import ViewBox
        from ..model.units.lengths import Length

        root = self.root
        name = ("width", "height")[side]
        old, box = getattr(root, name), root.view_box
        if value is not None and old is not None and box is not None:
            old_length = old if isinstance(old, Length) else Length(float(old))
            if box[2 + side] == old_length.value:
                new = Length.from_string(value) if isinstance(value, str) else value
                new_length = new if isinstance(new, Length) else Length(float(new))
                if new_length.unit is not old_length.unit and new_length.absolute and old_length.absolute:
                    new_length = new_length.to(old_length.unit)
                parts = [*box]
                parts[2 + side] = new_length.value
                root.view_box = ViewBox(*parts)
        root.set(name, value)
        self._fit_background()

    @property
    def auto_size(self) -> bool:
        """Whether the canvas is computed from the content (no ``width``, ``height`` or ``viewBox`` set).

        Examples
        --------

        >>> from svgwriter import Document, Rect
        >>> Document().auto_size, Document(10, 10).auto_size
        (True, False)
        """
        root = self.root
        return root.get("width") is None and root.get("height") is None and root.view_box is None

    def content_bbox(self, *, padding: float = 0.0) -> BBox:
        """Union of the top-level content's stroke-inclusive bounds, grown by *padding*.

        Parameters
        ----------
        padding : float, optional
            Margin added on every side. Defaults to 0.0.

        Returns
        -------
        BBox
            The bounds; :attr:`BBox.empty` at the origin when the content has no measurable shape.

        See Also
        --------
        fit : Apply the bounds as the canvas size.

        Examples
        --------

        >>> from svgwriter import Document, Rect
        >>> doc = Document()
        >>> doc.content_bbox().empty
        True
        >>> _ = doc.rect(10, 10, 20, 20)
        >>> doc.content_bbox(padding=2)
        BBox(x=8.0, y=8.0, width=24.0, height=24.0)
        """
        box = BBox.empty_at()
        for element in self:
            part = getattr(element, "visual_bbox", None)
            if part is not None:
                box = box.union(part)
        return box.grow(padding)

    def fit_to_content(self, *, padding: float = 0.0) -> Self:
        """Set ``viewBox``, ``width`` and ``height`` to the content bounds (plus *padding*) and return ``self``.

        Parameters
        ----------
        padding : float, optional
            Margin added on every side. Defaults to 0.0.

        Returns
        -------
        Document
            This document, for chaining.

        See Also
        --------
        content_bbox : The bounds that are applied.

        Examples
        --------

        >>> from svgwriter import Document, Rect
        >>> doc = Document()
        >>> _ = doc.rect(10, 10, 20, 20)
        >>> doc.fit_to_content(padding=2).root.view_box
        ViewBox(min_x=8.0, min_y=8.0, width=24.0, height=24.0)
        """
        box = self.content_bbox(padding=padding)
        if not box.empty:
            self.root.view_box = (box.x, box.y, box.width, box.height)
            self.root.update(width=box.width, height=box.height)
            self._fit_background()
        return self

    @contextmanager
    def _sized(self) -> Generator[None, None, None]:
        if not self.auto_size:
            self._fit_background()
            yield
            return
        saved = dict(self.root.attributes)
        self.fit_to_content()
        try:
            yield
        finally:
            self.root.attributes = saved
