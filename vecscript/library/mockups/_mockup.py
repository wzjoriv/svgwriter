"""
``Mockup``: the base of the device and window mockups, a layout that draws a frame around one piece of content.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from typing import TYPE_CHECKING, Any, ClassVar, Generic, Literal, TypeVar, overload

from ..._internal._boxes import measured_box
from ..._internal._constants import ELEVATION_ROLES
from ..._internal._messages import one_of, suggest
from ..._internal._parts import BASE, EDITS, PARTS, adopt, capture, saved_edits
from ..._internal._roles import role_name
from ...model.elements import Group, Rect
from ...model.elements.core import Element
from ...model.layout import Layout
from ...model.pathdata.data import BBox
from ...model.units.sizes import PageSize, resolve_size
from ._constants import CONTENT, FITS, PART, SCREEN

if TYPE_CHECKING:
    from ...types import RoleLike

__all__ = ["FitMode", "Mockup", "Option", "ScreenSize", "Shadow", "content_size", "device_size", "role", "sample"]

FitMode = Literal["contain", "cover", "fill", "none"]
"""How content is scaled to a mockup's screen (see :attr:`Mockup.content_fit`)."""
ScreenSize = "str | PageSize | tuple[float, float]"
"""A screen size: a name from ``vs.sizes``, a :class:`~vecscript.PageSize` or a width and height in user units."""
Shadow = "RoleLike | float | None"
"""A mockup's shadow: an elevation role of the theme (``"card"``, ``"raised"``, ``"overlay"``, or its :class:`~vecscript.Role`) or a
level."""
T = TypeVar("T")
_MISSING: Any = object()
_LAYOUT_ONLY = ("padding", "width", "height", "min_width", "max_width", "min_height", "max_height", "aspect_ratio")
"""Layout keywords that do not apply to a mockup, whose size is its screen's."""
_BACKING = ("box", "border")
"""The parts of the layout box behind a mockup (from `fill`, `stroke` and `stroke_width`)."""


def role(name: str) -> str:
    """The theme role ``mockup.<name>`` of a mockup part."""
    return role_name("mockup", name)


def device_size(size: str | PageSize | tuple[float, float]) -> tuple[float, float]:
    """The width and height in user units of a screen given as a size name, a :class:`~vecscript.PageSize` or a pair."""
    width, height = (side.to_user_units() for side in resolve_size(size).lengths)
    return width, height


def content_size(size: str | PageSize | tuple[float, float] | None, content: Element | None,
                 minimum: tuple[float, float], *, empty: tuple[float, float] | None = None) -> tuple[float, float]:
    """The screen's size: *size* when given, else the content's own size and at least *minimum*.

    Without content to measure it is *empty*, or *minimum* when that is None.
    """
    if size is not None:
        return device_size(size)
    box = None if content is None else measured_box(content.bbox)
    if box is None:
        return minimum if empty is None else empty
    return max(box.width, minimum[0]), max(box.height, minimum[1])


def sample(width: float, height: float) -> Element:
    """A page of colored bars, the content of the mockups' previews."""
    page = Group(Rect(0, 0, width, height, fill="#eef2ff"))
    for index, (left, top, wide, tall) in enumerate(((0.08, 0.1, 0.84, 0.22), (0.08, 0.38, 0.4, 0.2),
                                                       (0.52, 0.38, 0.4, 0.2), (0.08, 0.64, 0.84, 0.06))):
        page.add(Rect(left * width, top * height, wide * width, tall * height, rx=min(width, height) * 0.03,
                      fill=("#6366f1", "#a5b4fc", "#c7d2fe", "#e0e7ff")[index]))
    return page


def _check_fit(mockup: Mockup, value: Any) -> FitMode:
    if value not in FITS:
        hint = suggest(value, FITS, n=1) if isinstance(value, str) else ""
        raise ValueError(f"fit is {one_of(FITS)}, got {value!r}{hint}")
    return value  # type: ignore[no-any-return]


def _check_shadow(mockup: Mockup, value: Any) -> str | float | None:
    from ...model.theme.roles import as_role_name

    value = as_role_name(value)
    if value is None or isinstance(value, str) and value in ELEVATION_ROLES:
        return value  # type: ignore[no-any-return]
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
        return float(value) if value else None
    raise ValueError(f"a mockup's shadow is {', '.join(map(repr, ELEVATION_ROLES))}, a level of 0 or more, or None; "
                     f"got {value!r}")


def _check_size(mockup: Mockup, value: Any) -> Any:
    if value is not None:
        device_size(value)
    return value


def _check_radius(mockup: Mockup, value: Any) -> float | None:
    return None if value is None else float(value)


class Option(Generic[T]):
    """A parameter of a mockup: reading it gives its value, setting it checks the value and draws the mockup again.

    Parameters
    ----------
    check : callable, optional
        ``check(mockup, value)`` returns the value to keep or raises for a wrong one. Defaults to None, any value.
    doc : str, optional
        What the parameter is, shown as its documentation. Defaults to ``""``.
    """

    def __init__(self, check: Callable[[Any, Any], T] | None = None, doc: str = "") -> None:
        self.check = check
        self.__doc__ = doc
        self.name = ""

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name

    @property
    def field(self) -> str:
        """The instance field holding the value."""
        return f"_option_{self.name}"

    @overload
    def __get__(self, mockup: None, owner: type) -> Option[T]: ...
    @overload
    def __get__(self, mockup: object, owner: type) -> T: ...
    def __get__(self, mockup: object, owner: type) -> Any:
        if mockup is None:
            return self
        return mockup.__dict__[self.field]

    def __set__(self, mockup: Mockup, value: Any) -> None:
        mockup._change(self.field, value if self.check is None else self.check(mockup, value))


def _same(drawn: tuple[Any, ...], now: tuple[Any, ...]) -> bool:
    """Whether the parameter values a mockup was drawn with are its values now (elements by identity)."""
    return len(drawn) == len(now) and all(
        old is new or not isinstance(old, Element) and not isinstance(new, Element) and type(old) is type(new)
        and old == new for old, new in zip(drawn, now, strict=True))


class Mockup(Layout):
    """A device or a window drawn around one piece of content: the base of :mod:`vecscript.mockups`.

    The content is fitted to the screen (see :meth:`~vecscript.Element.fit`), lined up with its top, and clipped
    to it. :attr:`screen` is the area the content shows in, a placement target like any element
    (``label.place(phone.screen.top_right)``), :attr:`content` is what it shows and :attr:`parts` are the named
    pieces of the frame around it (``phone.parts.bezel``), whose edits are kept when the mockup draws again and
    saved with it. Setting a parameter (``phone.status = "10:10"``, ``phone.content = other``) draws the mockup
    again, and so does content that changes size. It is a layout, so it goes in stacks and grids by the size of
    what it draws; its top left corner is at its origin.

    A new mockup subclasses it and defines :meth:`insets`, the room the frame takes around the screen, and
    :meth:`decorate`, which draws the frame around the screen's box and returns its parts by name, using
    :meth:`view` where the content shows.

    Parameters
    ----------
    content : Element, optional
        What the screen shows, drawn at any size. Defaults to None, an empty screen.
    size : str, PageSize or (float, float), optional
        The screen's size: a name from ``vs.sizes`` (``"phone"``, ``"desktop"``, any with a ``-landscape``
        suffix), a :class:`~vecscript.PageSize`, or a width and height in user units. Defaults to None: the
        mockup's own default.
    fit : {"contain", "cover", "fill", "none"}, optional
        How the content is scaled to the screen: whole inside it, covering it (cropped by the screen), stretched,
        or kept at its size at the top left (:attr:`content_fit`). Defaults to ``"contain"``.
    corner_radius : float, optional
        Corner radius of the screen or the window. Defaults to None: the mockup's own default.
    shadow : str, Role or float, optional
        How high the mockup floats over the page: a theme elevation role (``"card"``, ``"raised"``,
        ``"overlay"`` or its :class:`~vecscript.Role`, as for a layout's box, restyled by the theme) or an elevation level (1 for a card, 3 for an
        overlay). Defaults to None, no shadow.
    parts : mapping, optional
        Attribute edits per named part (``{"bezel": {"opacity": 0.5}}``), as a saved mockup records them; None
        removes the attribute. Defaults to None.
    **kwargs
        Attributes of the mockup's group (``id=``, ``opacity=``, ``transform=``); ``color_scheme="dark"`` shows
        the mockup and its content in the dark side of the theme (see :attr:`vecscript.Element.color_scheme`).
        ``fill=``, ``stroke=`` and ``stroke_width=`` paint a layout box (:attr:`~vecscript.Layout.box`) the
        size of the mockup behind it, kept through every redraw.

    Raises
    ------
    ValueError
        If `fit` or `shadow` is out of range, or the subclass finds the screen or the radius wrong.
    TypeError
        For layout keywords that do not apply to a mockup (``padding=``, ``width=``, ``aspect_ratio=``, ...),
        and for former keywords (``screen=``, ``radius=``, ``dark=``), naming the current one.

    See Also
    --------
    vecscript.mockups.Phone : A phone around a screen.
    vecscript.mockups.Browser : A browser window around a page.

    Notes
    -----
    The colors are the theme's ``mockup.*`` roles (``mockup.bezel``, ``mockup.screen``, ``mockup.chrome``, ...), so
    a theme restyles every mockup. Each mockup is a component (``mockups.phone``, ...): a saved file keeps its
    parameters and part edits and opens as the class.

    Examples
    --------
    A mockup of its own: a plain card with a band along its top.

    >>> import vecscript as vs
    >>> class Card(vs.mockups.Mockup):
    ...     def insets(self):
    ...         return (24.0, 8.0, 8.0, 8.0)
    ...
    ...     def decorate(self, box):
    ...         outer = vs.rect(0, 0, box.right + 8, box.bottom + 8, rx=10).as_role("mockup.bezel")
    ...         return {"body": outer, "view": self.view(box, radius=4)}
    >>> card = Card(vs.rect(0, 0, 200, 120, fill="teal"), (200, 120))
    >>> card.screen.bbox, sorted(card.parts)
    (BBox(x=8.0, y=24.0, width=200.0, height=120.0), ['body', 'screen', 'view'])
    >>> card.parts.body.opacity = 0.5
    >>> card.size = (300, 120)
    >>> card.screen.width, card.parts.body.opacity
    (300.0, 0.5)
    """

    _takes_children: ClassVar[bool] = False
    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "content": ("_option_content", None), "size": ("size", None), "fit": ("content_fit", "contain"),
        "corner_radius": ("corner_radius", None), "shadow": ("shadow", None)}
    default_color_scheme: ClassVar[str | None] = None
    """The ``color_scheme`` a mockup of the class gets unless given one (``"dark"`` for a terminal)."""
    _screen_name: ClassVar[str] = "a mockup's screen"
    """How errors name the screen (``"a phone screen"``)."""

    size = Option(_check_size, "The screen's size as given: a size name, a PageSize, a pair, or None.")
    content_fit = Option(_check_fit, "How the content is scaled to the screen: ``\"contain\"``, "
                                          "``\"cover\"``, ``\"fill\"`` or ``\"none\"`` (the `fit` argument).")
    corner_radius: ClassVar[Option[float | None]] = Option(  # type: ignore[assignment]
        _check_radius, "Corner radius of the screen or the window, or None for the mockup's default.")
    shadow: ClassVar[Option[str | float | None]] = Option(  # type: ignore[assignment]
        _check_shadow, "The shadow: a theme elevation token, a level, or None for none.")

    def __init__(self, content: Element | None = None, size: str | PageSize | tuple[float, float] | None = None, *,
                 fit: FitMode = "contain", corner_radius: float | None = None, shadow: RoleLike | float | None = None,
                 parts: Mapping[str, Mapping[str, Any]] | None = None, **kwargs: Any) -> None:
        for name in _LAYOUT_ONLY:
            if name in kwargs:
                raise TypeError(f"{type(self).__name__}() takes no {name}=: a mockup is sized by its screen; "
                                "set size= or put it in an vs.Overlay for room around it")
        if self.default_color_scheme is not None:
            kwargs.setdefault("color_scheme", self.default_color_scheme)
        edits = {name: dict(change) for name, change in (parts or {}).items()}
        super().__init__(parts={name: edits.pop(name) for name in _BACKING if name in edits}, **kwargs)
        vars(self)[EDITS] = edits
        fields = {"_option_content": content, "_option_size": _check_size(self, size),
                  "_option_content_fit": _check_fit(self, fit),
                  "_option_corner_radius": _check_radius(self, corner_radius),
                  "_option_shadow": _check_shadow(self, shadow)}
        for name, value in fields.items():
            object.__setattr__(self, name, value)
        self._draw()

    def _preset(self, **options: Any) -> None:
        """Check and keep a subclass's own parameters, before the base constructor draws the mockup."""
        for name, value in options.items():
            option = getattr(type(self), name)
            object.__setattr__(self, option.field, value if option.check is None else option.check(self, value))

    def radius_or(self, default: float) -> float:
        """The screen's corner radius in user units: `corner_radius`, or *default* when it is None.

        Parameters
        ----------
        default : float
            The radius the mockup draws when none is given (a phone's depends on its screen).

        Returns
        -------
        float
            The radius to draw with.

        Examples
        --------
        >>> import vecscript as vs
        >>> phone = vs.mockups.Phone()
        >>> phone.radius_or(40), vs.mockups.Phone(corner_radius=20).radius_or(40)
        (40.0, 20.0)
        """
        given: float | None = self.__dict__.get("_option_corner_radius")
        return float(default if given is None else given)

    def insets(self) -> tuple[float, float, float, float]:
        """The room the frame takes around the screen: top, right, bottom and left, in user units.

        The screen's box starts at the left and top insets, and the mockup's layout size is the screen plus all
        four. A subclass returns its own; the base has none.

        Returns
        -------
        (float, float, float, float)
            The top, right, bottom and left insets.

        Examples
        --------
        >>> import vecscript as vs
        >>> phone = vs.mockups.Phone()
        >>> phone.insets()
        (14.0, 14.0, 14.0, 14.0)
        """
        return (0.0, 0.0, 0.0, 0.0)

    def decorate(self, box: BBox) -> Mapping[str, Element | None]:
        """Draw the frame around the screen *box* and return its parts by name, in drawing order.

        Each part without a parent is added to the mockup in order; parts placed inside another part stay where
        they are and are only named. A None part is left out. Call :meth:`view` for the screen, the group the
        content shows in; its face is the ``screen`` part. The base draws the bare screen.

        Parameters
        ----------
        box : BBox
            The screen's box in the mockup's coordinates.

        Returns
        -------
        mapping of str to Element or None
            The parts by name.

        Examples
        --------
        >>> import vecscript as vs
        >>> mockup = vs.mockups.Mockup(vs.rect(0, 0, 40, 30), (40, 30))
        >>> list(mockup.parts)
        ['view', 'screen']
        """
        return {"view": self.view(box)}

    def view(self, box: BBox, *, radius: float | None = None, clip: Element | None = None) -> Group:
        """The screen at *box*: its face (the ``screen`` part) and the content fitted on it, clipped.

        Parameters
        ----------
        box : BBox
            The screen's box.
        radius : float, optional
            Corner radius of the face and the clip. Defaults to None, square corners.
        clip : Element, optional
            The shape the group is clipped to instead of the face's (a window clips to its rounded bottom
            corners). Defaults to None.

        Returns
        -------
        Group
            The face and the content, clipped; add the parts drawn over the content (a status bar) to it.

        Examples
        --------
        >>> import vecscript as vs
        >>> page = vs.mockups.Mockup(vs.rect(0, 0, 10, 10), (40, 40))
        >>> page.view(vs.BBox(0, 0, 40, 40)).tag
        'g'
        """
        face = Rect(box.x, box.y, box.width, box.height, rx=radius).as_role(role(SCREEN))
        vars(face)[PART] = SCREEN
        holder = Group()
        vars(holder)[PART] = CONTENT
        shown = self.__dict__.get("_showing")
        if shown is not None:
            holder.add(shown)
            drawn = holder.bbox
            if not drawn.empty and drawn.width > 0 and drawn.height > 0:
                if self.content_fit == "none":
                    holder.translate(box.x - drawn.x, box.y - drawn.y)
                else:
                    holder.fit(box, mode=self.content_fit, at="top")
        screen = Group(face, holder)
        screen.clip(Rect(box.x, box.y, box.width, box.height, rx=radius) if clip is None else clip)
        return screen

    def lift(self, body: Element) -> Group | None:
        """Give *body* the mockup's :attr:`shadow`: a group around it for a token, its filter for a level.

        Parameters
        ----------
        body : Element
            The part that casts the shadow (a phone's body, a window's background).

        Returns
        -------
        Group or None
            The group holding *body* in the token's role, to draw in its place (the ``shadow`` part); None for
            a level or no shadow.

        Examples
        --------
        >>> import vecscript as vs
        >>> body = vs.rect(0, 0, 10, 10)
        >>> vs.mockups.Window(shadow="card").lift(body).classes
        ['role-card']
        """
        shadow = self.shadow
        if shadow is None:
            return None
        if isinstance(shadow, str):
            return Group(body).as_role(shadow)
        from ..._internal._presets import FILTERS

        body.filter = FILTERS.get("elevation")(shadow)  # type: ignore[attr-defined]
        return None

    def screen_size(self, shown: Element | None) -> tuple[float, float]:
        """The screen's width and height for the content *shown*: :attr:`size`, or the mockup's default.

        Parameters
        ----------
        shown : Element or None
            What the screen shows.

        Returns
        -------
        (float, float)
            The width and height in user units.

        Examples
        --------
        >>> import vecscript as vs
        >>> phone = vs.mockups.Phone()
        >>> phone.screen_size(None)
        (360.0, 760.0)
        """
        size = self.size
        if size is None:
            box = None if shown is None else measured_box(shown.bbox)
            return (0.0, 0.0) if box is None else (box.width, box.height)
        return device_size(size)

    def shown(self) -> Element | None:
        """What the screen shows, built from :attr:`content` (an editor turns code into a code block).

        Returns
        -------
        Element or None
            The content as given here; subclasses build it from text.

        Examples
        --------
        >>> import vecscript as vs
        >>> dot = vs.circle(50, 50, 50)
        >>> vs.mockups.Window(dot).shown() is dot
        True
        """
        content = self.__dict__.get("_option_content")
        return content if isinstance(content, Element) else None

    @property
    def screen(self) -> Rect:
        """The screen: the rectangle the content is fitted to and clipped by.

        It is a part of the mockup, so its points (``center``, ``top_left``, ...) and :attr:`bbox` place other
        elements on the screen wherever the mockup moves.

        Raises
        ------
        LookupError
            If the screen was removed by hand.

        Examples
        --------
        >>> import vecscript as vs
        >>> window = vs.mockups.Browser(size=(640, 400)).translate(10, 10)
        >>> doc = vs.Document(700, 520)
        >>> _ = doc.add(window)
        >>> tag = doc.add(vs.text("Live", font_size=12)).place(window.screen.center)
        >>> round(tag.position.x), round(tag.position.y)
        (330, 262)
        """
        self.settle()
        found = self._find(SCREEN)
        if found is None:
            raise LookupError(f"this {type(self).__name__} has no screen: it was changed after it was drawn")
        return found  # type: ignore[return-value]

    @property
    def content(self) -> Element | None:
        """What the screen shows (its fitting is on the group around it), or None; setting it swaps it.

        For an editor or a terminal given text it is the code block drawn from the text.

        Examples
        --------
        >>> import vecscript as vs
        >>> dot = vs.circle(10, 10, 10)
        >>> phone = vs.mockups.Phone(dot)
        >>> phone.content is dot
        True
        >>> phone.content = vs.rect(0, 0, 360, 760, fill="teal")
        >>> phone.content.get("fill")
        'teal'
        """
        self.settle()
        holder = self._find(CONTENT)
        if holder is None:
            return self.shown()
        return next((child for child in holder.children if isinstance(child, Element)), None)

    @content.setter
    def content(self, value: Element | None) -> None:
        old = self.__dict__.get("_option_content")
        self._change("_option_content", value)
        if old is not None and old is not value and old.parent is not None and old.parent.__dict__.get(PART) == CONTENT:
            old.parent.remove(old)

    def redraw(self) -> None:
        """Draw the mockup again now, keeping the edits of its parts (it also happens on its own).

        Examples
        --------
        >>> import vecscript as vs
        >>> phone = vs.mockups.Phone()
        >>> phone.parts.bezel.opacity = 0.5
        >>> phone.redraw()
        >>> phone.parts.bezel.opacity
        0.5
        """
        self._draw()

    def arrange(self, children: list[Element], width: float | None, height: float | None) -> tuple[float, float]:
        """Draw the mockup again when a parameter or the content's size changed, and return its size.

        See :meth:`Layout.arrange`.
        """
        if not self._current():
            self._draw()
        return self.__dict__.get("_outer", (0.0, 0.0))  # type: ignore[no-any-return]

    def _local_bbox(self) -> BBox:
        """The box around what the mockup draws: its layout box and what stands out of it (a phone's buttons)."""
        box = super()._local_bbox()
        with self._held():
            drawn = Group._local_bbox(self)
        return box if drawn is None else box.union(drawn)

    def _values(self) -> tuple[Any, ...]:
        """Every parameter's current value, in the order of the classes' ``_parameters``."""
        values: dict[str, Any] = {}
        for klass in reversed(type(self).__mro__):
            for name, (attribute, _) in klass.__dict__.get("_parameters", {}).items():
                values[name] = getattr(self, attribute)
        return tuple(values.values())

    def _current(self) -> bool:
        drawn = self.__dict__.get("_drawn")
        if drawn is None or not _same(drawn[0], self._values()):
            return False
        holder = self._find(CONTENT)
        shown = None if holder is None else next((c for c in holder.children if isinstance(c, Element)), None)
        return (None if shown is None else shown.bbox) == drawn[1]

    def _change(self, field: str, value: Any) -> None:
        """Set a parameter and draw again, restoring the old value when the new one can't be drawn."""
        old = self.__dict__.get(field, _MISSING)
        setattr(self, field, value)
        if "_drawn" not in self.__dict__:
            return
        try:
            self._draw()
        except Exception:
            if old is _MISSING:
                delattr(self, field)
            else:
                setattr(self, field, old)
            self._draw()
            raise

    def _draw(self) -> None:
        """Draw the frame and the content again, keeping the edits of the named parts."""
        vars(self)[PARTS] = self._drawn_parts()
        capture(self)
        shown = self.shown()
        width, height = self.screen_size(shown)
        if width <= 0 or height <= 0:
            raise ValueError(f"{self._screen_name} needs a positive width and height, got {self.size!r}")
        top, right, bottom, left = self.insets()
        vars(self)["_showing"] = shown
        try:
            drawn = {name: part for name, part in self.decorate(BBox(left, top, width, height)).items()
                     if part is not None}
        finally:
            vars(self).pop("_showing", None)
        backing = [part for part in (self._drawn_box, self._border) if part is not None]
        self.clear()
        for index, part in enumerate(backing):
            self.insert(index, part)
        for part in drawn.values():
            if part.parent is None:
                self.add(part)
        for name, part in drawn.items():
            vars(part)[PART] = name
        named = dict(drawn)
        face = self._find(SCREEN)
        if face is not None:
            named.setdefault(SCREEN, face)
        adopt(self, named)
        vars(self).pop(PARTS, None)
        self._outer = (left + width + right, top + height + bottom)
        now = self.content
        self._drawn = (self._values(), None if now is None else now.bbox)

    def _walk(self) -> Iterator[Element]:
        """The mockup's own elements in drawing order, without going into the content."""
        stack = [child for child in reversed(self.children) if isinstance(child, Element)]
        while stack:
            node = stack.pop()
            yield node
            if node.__dict__.get(PART) != CONTENT:
                stack.extend(child for child in reversed(node.children) if isinstance(child, Element))

    def _find(self, name: str) -> Element | None:
        return next((node for node in self._walk() if node.__dict__.get(PART) == name), None)

    def _drawn_parts(self) -> dict[str, Element]:
        found: dict[str, Element] = {}
        for node in self._walk():
            name = node.__dict__.get(PART)
            if isinstance(name, str) and name != CONTENT:
                found.setdefault(name, node)
        return found

    def _layout_parts(self) -> dict[str, Element]:
        """The layout's box, if any, and the parts :meth:`decorate` named."""
        return {**super()._layout_parts(), **self._drawn_parts()}

    def _part_baseline(self, name: str) -> dict[str, Any]:
        base = self.__dict__.get(BASE, {})
        return dict(base[name]) if name in base else super()._part_baseline(name)

    def _part_edits(self) -> dict[str, dict[str, Any]]:
        """The edits of the named parts since they were drawn, as data (saved with the parameters)."""
        backing = {name: change for name, change in super()._part_edits().items() if name in _BACKING}
        vars(self)[PARTS] = self._drawn_parts()
        try:
            return {**backing, **saved_edits(self)}
        finally:
            vars(self).pop(PARTS, None)

    def _duplicate(self) -> Element:
        duplicate = super()._duplicate()
        fields = duplicate.__dict__
        for name in (EDITS, BASE):
            if name in fields:
                fields[name] = {part: dict(change) for part, change in fields[name].items()}
        content = self.__dict__.get("_option_content")
        if isinstance(content, Element):
            holder = duplicate._find(CONTENT) if isinstance(duplicate, Mockup) else None
            inside = None if holder is None else next(
                (child for child in holder.children if isinstance(child, Element)), None)
            copied = inside if inside is not None else content.clone()
            fields["_option_content"] = copied
            drawn = fields.get("_drawn")
            if drawn is not None:
                fields["_drawn"] = (tuple(copied if value is content else value for value in drawn[0]), drawn[1])
        return duplicate

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.size!r}>"
