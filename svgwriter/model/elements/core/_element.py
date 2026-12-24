"""
The ``Element`` base class and the element registry.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any, ClassVar, Final, Literal, TypeVar, overload

from ...._internal import _generation
from ...._internal._boxes import BOXES, SHAPE_BOXES
from ...._internal._component import CALL, MADE_BY, declare, to_plain
from ...._internal._constants import (
    COMPUTED_MEMO,
    CONNECTOR_LABEL,
    DEFAULT_PRECISION,
    FOLLOWERS,
    HOVER_STYLE,
    ISOLATED_LAYERS,
)
from ...._internal._follow import is_follower, track
from ...._internal._generation import _CURRENT, _IDS, _SHAPES, Attributes, Children
from ...._internal._parts import DRAWN, EDITED, EDITS, PARTS, edited, remember
from ...._internal._theme_frames import BUILT_IN, built_in
from ....errors import UnknownAttributeError, UnknownKeywordError
from ...attributes.names import KNOWN_ATTRIBUTES, UNSUPPORTED_ATTRIBUTES, svg_name
from ...attributes.values import format_value
from ._access import AttributeAccess
from ._categories import Category, ContentModel
from ._compose import Composable
from ._constants import GEOMETRY_PROPERTIES, INSTANCE_FIELDS, MOVES, OPEN_PREFIXES
from ._construct import Construction
from ._display import Displayable
from ._factory import _Shortcut
from ._forward import forward_common
from ._linking import Linking
from ._order import DrawingOrder
from ._query import Queryable
from ._spelled import overwritten, parameters, python_property, repeated, respelled
from ._tree import TreeEditing

if TYPE_CHECKING:
    from ...._internal._typing import Self
    from ....types import Child
    from .._accessors import Interactions
    from .._motion import Motion
    from ..structure import Use

__all__ = [
    "AttrValue",
    "Category",
    "ContentModel",
    "Element",
]

E = TypeVar("E", bound="Element")
T = TypeVar("T")
C = TypeVar("C", bound="Element | str")

AttrValue = Any
"""A value for ``attributes=``, written as the attribute's SVG text.

Examples
--------
>>> import svgwriter as svg
>>> svg.rect(0, 0, 4, 4, attributes={"data-kind": "key", "rx": 1}).get("data-kind")
'key'
"""
_ABSENT: Any = object()


_RENAMED: Final = {"append": ".add(child)", "extend": ".add_all(children)", "z": ".z_index for the drawing order",
                   "definitions": ".defs", "rgba": ".to_array(alpha=True)",
                   "connector": ".line(a, b) or .path(a, b, kind=) to join two elements"}
"""Former element methods and properties, with what to write instead."""


class Element(Construction, AttributeAccess, TreeEditing, DrawingOrder, Queryable, Displayable, Composable, Linking):
    """Base class for every SVG element.

    Attributes are kept in ``attributes`` under their SVG names; keyword
    arguments use Python spelling (``stroke_width``, ``class_``,
    ``xlink_href``) and are translated by :func:`svg_name`.

    Parameters
    ----------
    *children : Element or str
        Child elements and text nodes.
    id : str, optional
        The element id. Defaults to None.
    attributes : mapping, optional
        Extra attributes given by their SVG names. Defaults to None.
    **extra
        Any other attribute, Python spelling.

    Raises
    ------
    UnknownKeywordError
        If a keyword is not a known SVG attribute.
    TypeError
        If a keyword spells the attribute of a parameter another way (``stdDeviation=`` where the class takes
        ``std_deviation=``), two keywords set one attribute, or an ``attributes=`` entry is one a parameter
        writes over; the message names the parameter to use.

    See Also
    --------
    svgwriter.model.elements.Container : Elements that hold children.

    Examples
    --------
    >>> import svgwriter as svg
    >>> el = svg.rect(0, 0, 10, 10, stroke_width=2)
    >>> el.tag, el.attributes["stroke-width"]
    ('rect', 2)
    """

    tag: ClassVar[str] = ""
    _auto_id: bool = False
    _arranges_children: ClassVar[bool] = False
    """True for layout groups, which place their children before any child is measured."""
    _id_owner: Element | None = None
    namespace: ClassVar[str | None] = None
    category: ClassVar[Category] = Category.OTHER
    content_model: ClassVar[ContentModel] = ContentModel.ELEMENTS
    _registry: ClassVar[dict[str, type[Element]]] = {}
    _forward_common = staticmethod(forward_common)
    _z_attribute: ClassVar[bool] = False
    """True for the light sources whose ``z=`` is the SVG ``z`` attribute; elsewhere ``z=`` sets :attr:`z`."""

    def __init_subclass__(
        cls,
        *,
        tag: str | None = None,
        category: Category | None = None,
        content_model: ContentModel | None = None,
        native: Mapping[str, Callable[..., Any]] | None = None,
        **kwargs: Any,
    ) -> None:
        """Register a new element class: by its SVG `tag`, or else as a class saved as itself.

        A subclass defined outside svgwriter is saved with its constructor arguments under its import path
        (``"mypkg.widgets.Badge"``), and opening the file builds it again while its module is loaded (see the
        Components guide); ``@svg.component`` also lists it. `native` maps output formats to native writers
        (``{"pptx": write_badge}``).
        """
        super().__init_subclass__(**kwargs)
        if category is not None:
            cls.category = category
        if content_model is not None:
            cls.content_model = content_model
        if tag is not None:
            cls.tag = tag
            Element._registry[tag] = cls
        declare(cls, native, tag=tag)

    def __init__(
        self,
        *children: Child,
        id: str | None = None,
        attributes: Mapping[str, AttrValue] | None = None,
        **extra: AttrValue,
    ) -> None:
        fields = self.__dict__
        fields["attributes"] = Attributes()
        fields["children"] = Children()
        fields["parent"] = None
        frame = built_in()
        if frame is not None:
            fields[BUILT_IN] = frame
        self.attributes: dict[str, AttrValue]
        self.children: list[Child]
        self.parent: Element | None
        if id is not None:
            self.id = id
        known = parameters(type(self))
        for name, value in (attributes or {}).items():
            parameter = None if name.startswith("{") else known.defaulted.get(svg_name(name))
            if parameter is not None:
                raise overwritten(type(self), name, value, parameter)
            self.set(name, value)
        if "attrs" in extra:
            raise TypeError(f"{type(self).__name__}() takes attributes={{...}} for custom attributes, not attrs=")
        if "z_index" in extra:
            self.z_index = extra.pop("z_index")  # type: ignore[assignment]
        if "z" in extra and not self._z_attribute:
            raise TypeError(f"{type(self).__name__}() takes z_index= for the drawing order (z is the light position of fePointLight and feSpotLight)")
        given: dict[str, str] = {}
        for name, value in extra.items():
            key = svg_name(name)
            named = known.names.get(key)
            if named is not None and name not in named:
                raise respelled(type(self), name, value, min(named))
            if given.setdefault(key, name) != name:
                raise repeated(type(self), given[key], name)
            if key not in KNOWN_ATTRIBUTES and key not in UNSUPPORTED_ATTRIBUTES and not key.startswith(OPEN_PREFIXES):
                raise UnknownKeywordError(type(self).__name__, name, type(self))
        self._assign(**extra)
        self.add_all(children)

    def __getattr__(self, name: str) -> AttrValue:
        """Any SVG attribute by its Python name: ``el.stroke_width``, ``el.view_box``; ``el.viewBox`` reads the
        ``view_box`` property, as ``el.viewBox = ...`` sets it."""
        if name.startswith("__") or name.startswith("_") and not name.endswith("_") or name in INSTANCE_FIELDS:
            raise AttributeError(name)
        if name in _RENAMED and not (name == "z" and self._z_attribute):
            raise AttributeError(f"{type(self).__name__} has no {name!r}; use {_RENAMED[name]}", name=name, obj=self)
        key = svg_name(name)
        routed = python_property(type(self), key)
        if routed is not None and routed != name:
            return getattr(self, routed)
        if "attributes" in self.__dict__:
            value = self.get(key, _ABSENT)
            if value is not _ABSENT:
                return value
        _reraise_from_property(self, name)
        if name in GEOMETRY_PROPERTIES:
            raise AttributeError(f"<{self.tag}> has no geometry, so it has no {name}; shapes, text, groups, "
                                 "images and <use> have one", name=name, obj=self)
        if key in KNOWN_ATTRIBUTES:
            return None
        raise UnknownAttributeError(type(self).__name__, name, type(self))

    def __setattr__(self, name: str, value: AttrValue) -> None:
        if name in INSTANCE_FIELDS or name.startswith("_") and not name.endswith("_"):
            if name == "attributes":
                if type(value) is not Attributes:
                    value = Attributes(value)
            elif name == "children" and type(value) is not Children:
                value = Children(value)
            object.__setattr__(self, name, value)
            _CURRENT[0] = _SHAPES[0] = None
            if name != "parent" and (self.__dict__.get("parent") is not None or self.tag == "svg"):
                _IDS[0] = None
            return
        if name == "z" and not self._z_attribute:
            raise AttributeError(f"{type(self).__name__} has no 'z'; use .z_index for the drawing order", name=name, obj=self)
        wrong = _assignment_errors(type(self)).get(name)
        if wrong is not None:
            raise AttributeError(wrong, name=name, obj=self)
        key = svg_name(name)
        routed = None if hasattr(type(self), name) else python_property(type(self), key)
        if routed is not None:
            setattr(self, routed, value)
            return
        if hasattr(type(self), name) and not (key in KNOWN_ATTRIBUTES and _shortcut(type(self), name)):
            object.__setattr__(self, name, value)
            _CURRENT[0] = None
            if name not in MOVES:
                _SHAPES[0] = None
            return
        if key not in KNOWN_ATTRIBUTES and key not in self.attributes:
            if not type(self).__module__.startswith("svgwriter"):
                object.__setattr__(self, name, value)  # a field of a user's own subclass (``self.label = ...``)
                _CURRENT[0] = _SHAPES[0] = None
                return
            raise UnknownAttributeError(type(self).__name__, name, type(self))
        self.set(key, value)

    def __delattr__(self, name: str) -> None:
        if name in self.__dict__ or hasattr(type(self), name):
            object.__delattr__(self, name)
            _generation.bump()
        else:
            self.attributes.pop(svg_name(name), None)

    @property
    def animate(self) -> Motion:
        """Animation presets for this element: ``el.animate.fade_in(1).spin(2, begin=1)`` or ``el.animate("fade_in", 1)``.

        Returns
        -------
        Motion
            Chainable presets that add SMIL animation children.

        Examples
        --------
        >>> import svgwriter as svg
        >>> _ = svg.rect(0, 0, 10, 10).animate.fade_in()
        """
        from .._motion import Motion

        return Motion(self)

    @property
    def interact(self) -> Interactions[Self]:
        """Interaction presets for this element: ``button.interact.button()`` or ``button.interact("button")``;
        add your own with ``@svg.registry.interaction``.

        Returns
        -------
        Interactions
            The presets; each call applies one and returns this element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> _ = svg.rect(0, 0, 10, 10).interact.highlight(stroke="crimson")
        >>> _ = svg.rect(0, 0, 10, 10).interact("highlight", stroke="crimson")
        """
        from .._accessors import Interactions

        return Interactions(self)

    def wireframe(self, *, stroke: str = "#0ea5e9", stroke_width: float | None = None,
                  bounds: bool = False) -> Any:
        """A copy drawn as thin outlines, to see the geometry under the paint (for debugging).

        Parameters
        ----------
        stroke : str, optional
            Outline color. Defaults to sky blue.
        stroke_width : float, optional
            Outline width in user units. Defaults to None: a hairline scaled to the drawing.
        bounds : bool, optional
            Also draw each shape's bounding box, dashed. Defaults to False.

        Returns
        -------
        Element
            The wireframe; this one is unchanged.

        See Also
        --------
        svgwriter.ops.wireframe : The function behind it.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.circle(5, 5, 4, fill="red").wireframe().style["fill"]
        'none'
        """
        from ....ops.wireframe import wireframe

        return wireframe(self, stroke=stroke, stroke_width=stroke_width, bounds=bounds)

    @property
    def home(self) -> Self:
        """The element as it was when its first per-frame animation was attached: a detached copy to start each frame from.

        A per-frame animation that sets the state from :attr:`home` (``element.matrix = element.home.matrix``, then a relative move)
        computes every frame afresh, so the motion never drifts and frames can be drawn in any order.

        Returns
        -------
        Self
            The copy :meth:`Scene.attach <svgwriter.video.Scene.attach>` took.

        Raises
        ------
        ValueError
            If no per-frame animation has been attached to this element.

        See Also
        --------
        svgwriter.library.registry.animation : Write a per-frame animation with ``per_frame=True``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Hop(svg.video.Scene):
        ...     width, height, duration = 40, 40, 1.0
        ...     def build(self, doc):
        ...         self.dot = doc.circle(20, 30, 4).animate.bob(height=10).element
        >>> scene = Hop()
        >>> scene.dot.cy = 31
        >>> float(scene.dot.home.cy)
        30.0
        """
        home = self.__dict__.get("_home")
        if home is None:
            raise ValueError(f"<{self.tag}> has no home yet: it is recorded when a per-frame animation is attached "
                             "(Scene.attach or element.animate.<name>)")
        return home  # type: ignore[no-any-return]

    def computed(self, name: str, default: object = None) -> object:
        """The value SVG would use for property *name* (SVG spelling or Python spelling).

        Looks at the inline ``style``, matching ``<style>`` rules, the
        presentation attribute, then ancestors for inherited properties.

        Parameters
        ----------
        name : str
            Property name, in SVG (``font-size``) or Python (``font_size``) spelling.
        default : object, optional
            Returned when the property is not set anywhere. Defaults to None.

        Returns
        -------
        object
            The property's value, written as SVG text when it is not a plain number,
            or *default*.

        Examples
        --------
        >>> import svgwriter as svg
        >>> g = svg.group(fill="red", font_size=30)
        >>> t = g.add(svg.text("hi", style="font-size: 12px"))
        >>> t.computed("fill"), t.computed("font_size"), t.computed("opacity", 1)
        ('red', '12px', 1)
        """
        from ...attributes.cascade import computed

        value = computed(self, svg_name(name), default)
        svg_value = getattr(value, "svg_value", None)
        return svg_value() if svg_value is not None and not isinstance(value, (int, float)) else value

    def plain(self) -> Element:
        """A copy made of SVG element classes only: components inside become the elements they draw.

        Layouts become plain groups (arranged first), shape classes plain paths or polygons, and
        your own subclasses their SVG base class, so the copy saves as plain SVG with the same
        drawing. The original is untouched.

        Returns
        -------
        Element
            The plain copy.

        See Also
        --------
        clone : A copy that keeps every class.

        Examples
        --------
        >>> import svgwriter as svg
        >>> column = svg.VStack(svg.rect(0, 0, 10, 4), svg.paths.Star(5, 5, 4), gap=2)
        >>> flat = column.plain()
        >>> type(flat).__name__, [type(child).__name__ for child in flat]
        ('Group', ['Rect', 'Path'])
        """
        return to_plain(self)  # type: ignore[no-any-return]

    @overload
    def clone(self: E, *, linked: Literal[False] = False) -> E: ...
    @overload
    def clone(self, *, linked: Literal[True]) -> Use: ...
    def clone(self, *, linked: bool = False) -> Element:
        """A deep, detached copy; or with *linked*, a ``<use>`` that renders this element.

        Parameters
        ----------
        linked : bool
            ``False`` copies the whole subtree (pixels included), so edits
            never reach the original. ``True`` returns a ``<use>``
            referencing this element (giving it an id), so edits to the
            original show through every linked clone. A linked clone of a
            ``<symbol>`` with a ``viewBox`` is that size; set its ``width``
            and ``height`` to draw it larger or smaller.

        Returns
        -------
        Element
            A copy of the same class, or a :class:`~svgwriter.Use`.

        See Also
        --------
        Use.unlinked : Turn one linked clone into an unlinked copy.

        Notes
        -----
        A copy keeps its ids until it joins a document. When it joins the
        document of the original (or any document where an id it carries is
        taken), each taken id gets a fresh one (``"r1"`` becomes ``"r1-2"``),
        and references inside the copy follow: ``url(#...)`` and ``#...``
        links, ``begin="r1.click"`` timing, events from ``animate.on`` and
        ``:hover`` rules from ``interact.hover``. Generated ids are numbered
        afresh in every document. Definitions outside the copy (gradients,
        filters, effects) stay shared; those inside it are copied with it.

        A copy of an element that follows others (a connector, a callout with
        a ``target``, a placement made with ``keep=True``) follows too: the
        copies of what it follows when those were copied with it, the same
        elements otherwise.

        A linked clone needs the original in the same document: placed
        anywhere, or unplaced, in which case it moves into ``<defs>`` when
        the ``<use>`` joins the document. ``copy.copy`` and ``copy.deepcopy``
        both behave like ``clone()``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> star = svg.circle(0, 0, 5, id="dot")
        >>> star.clone().id, star.clone(linked=True).tag
        ('dot', 'use')
        >>> doc = svg.Document(20, 20)
        >>> doc.add(star).id, doc.add(star.clone()).id
        ('dot', 'dot-2')
        """
        if linked:
            from ..structure import Use

            view = self.get("viewBox") if self.tag == "symbol" else None
            if view is None:
                return Use(self)
            from ...attributes.viewbox import ViewBox

            box = view if isinstance(view, ViewBox) else ViewBox.from_string(str(view))
            return Use(self, width=box.width, height=box.height)
        duplicate = self._duplicate()
        placed = {id(old): new for old, new in zip(self.iter(), duplicate.iter(), strict=True)}
        for node in duplicate.iter():
            for key, value in node.attributes.items():
                moved = _follow_copy(value, placed)
                if moved is not value:
                    node.attributes[key] = moved
            hover = node.__dict__.get(HOVER_STYLE)
            if hover:
                node.__dict__[HOVER_STYLE] = {key: _follow_copy(value, placed) for key, value in hover.items()}
            if "id" in node.attributes:
                node.__dict__["_copied_id"] = True
            if node.__dict__.get(CONNECTOR_LABEL) is not None:
                node.__dict__[CONNECTOR_LABEL] = placed.get(id(node.__dict__[CONNECTOR_LABEL]))
            made = node.__dict__.get(MADE_BY)
            if made is not None:
                node.__dict__[MADE_BY] = (made[0], *_follow_arguments(made[1:], placed))
            call = node.__dict__.get(CALL)
            if call is not None:
                node.__dict__[CALL] = _follow_arguments(call, placed)
            named = node.__dict__.get(PARTS)
            if named:
                node.__dict__[PARTS] = {name: placed.get(id(part), part) for name, part in named.items()}
                node.__dict__[EDITS] = {name: dict(change) for name, change in node.__dict__.get(EDITS, {}).items()}
        for node in [node for node in self.iter() if DRAWN in node.__dict__]:
            copy = placed[id(node)]
            if edited(node):
                copy.__dict__[DRAWN] = EDITED
            else:
                remember(copy)
        for node in [node for node in self.iter() if is_follower(node)]:
            copy = placed[id(node)]
            copy._follow_copied(placed)  # type: ignore[attr-defined]
            track(copy)
        return duplicate

    def _duplicate(self) -> Element:
        """The deep copy behind :meth:`clone`, ids and references untouched."""
        duplicate = type(self).__new__(type(self))
        object.__setattr__(duplicate, "__dict__", dict(self.__dict__))
        duplicate.parent = None
        duplicate.attributes = {
            k: v.clone() if hasattr(v, "clone") and not isinstance(v, Element) else v
            for k, v in self.attributes.items()
        }
        object.__setattr__(duplicate, "_id_owner", None)
        duplicate.__dict__.pop(FOLLOWERS, None)  # the original's pending layers and isolation cache stay its own
        duplicate.__dict__.pop(ISOLATED_LAYERS, None)
        duplicate.__dict__.pop(BOXES, None)  # boxes are kept per element
        duplicate.__dict__.pop(COMPUTED_MEMO, None)
        duplicate.__dict__.pop(SHAPE_BOXES, None)
        duplicate.__dict__.pop(DRAWN, None)
        duplicate.__dict__.pop("_id_index", None)
        if "_id_counts" in self.__dict__:
            duplicate.__dict__["_id_counts"] = dict(self.__dict__["_id_counts"])
        children = []
        for child in self.children:
            if isinstance(child, Element):
                copied = child._duplicate()
                copied.parent = duplicate
                children.append(copied)
            else:
                children.append(child)
        duplicate.children = children
        if self.tag == "svg":
            duplicate.__dict__["_clone_source"] = self
        shared = self.__dict__.get("_foreign_definitions")
        if shared:
            placed = {id(old): new for old, new in zip(self.iter(), duplicate.iter(), strict=True)}
            duplicate.__dict__["_foreign_definitions"] = {
                key: (source, placed.get(id(copy), copy)) for key, (source, copy) in shared.items()}
        return duplicate

    copy = clone
    """Same as :meth:`clone`."""

    def __copy__(self: E) -> E:
        return self.clone()

    def __deepcopy__(self: E, memo: dict[int, object]) -> E:
        return self.clone()


@functools.cache
@functools.cache
def _assignment_errors(cls: type) -> dict[str, str]:
    """Why assigning each public name of *cls* that would hide a method or miss a setting is refused.

    A constructor argument stored under another name (``VStack(align=)`` is ``align_items``) names that
    attribute; a method of the library (``rotate``, a stack's ``align``) is called, not assigned.
    """
    import inspect

    errors: dict[str, str] = {}
    owner = cls.__name__
    for name in dir(cls):
        if name.startswith("_") or _shortcut(cls, name):
            continue
        member = inspect.getattr_static(cls, name)
        function = member.__func__ if isinstance(member, (staticmethod, classmethod)) else member
        if inspect.isfunction(function) and function.__module__.startswith("svgwriter"):
            known = svg_name(name) in KNOWN_ATTRIBUTES
            errors[name] = (f"{owner}.{name} is the {name}() method; call it instead of assigning"
                            + (f", or set the {svg_name(name)!r} attribute with .set({svg_name(name)!r}, value)"
                               if known else ""))
    for klass in cls.__mro__:
        for name, (attribute, _) in klass.__dict__.get("_parameters", {}).items():
            if attribute == name or attribute.startswith("_"):
                continue
            what = f"{owner}.{name} is the {name}() method" if name in errors else f"{owner} has no {name!r} to assign"
            errors[name] = f"{what}; the {name}= argument is stored as {attribute}: assign {attribute} instead"
    return errors


def _shortcut(cls: type, name: str) -> bool:
    """Whether *name* on *cls* is a child-building shortcut (``g.filter(...)``), so assigning sets the attribute."""
    return any(isinstance(klass.__dict__.get(name), _Shortcut) for klass in cls.__mro__)


def _follow_copy(value: Any, placed: dict[int, Element]) -> Any:
    """*value* pointing at the copy of an element inside a cloned subtree, else *value* itself."""
    import dataclasses

    if isinstance(value, Element):
        return placed.get(id(value), value)
    for name in ("element", "source"):
        target = getattr(value, name, None)
        if isinstance(target, Element) and id(target) in placed and dataclasses.is_dataclass(value):
            return dataclasses.replace(value, **{name: placed[id(target)]})  # type: ignore[type-var]
    return value


def _follow_arguments(value: Any, placed: dict[int, Element]) -> Any:
    """The arguments of a component call (in tuples, lists and dicts) pointing at the copies in a cloned subtree."""
    if isinstance(value, (tuple, list)):
        return type(value)(_follow_arguments(item, placed) for item in value)
    if isinstance(value, dict):
        return {key: _follow_arguments(item, placed) for key, item in value.items()}
    return placed.get(id(value), value) if isinstance(value, Element) else value


@format_value.register(Element)
def _format_element(value: Element, precision: int = DEFAULT_PRECISION) -> str:
    return value.url.svg_value(precision)


def _reraise_from_property(element: object, name: str) -> None:
    """Run the property *name* again when the class has one, so an ``AttributeError`` raised inside its getter
    surfaces as itself instead of as a missing attribute (Python falls back to ``__getattr__`` on it)."""
    for klass in type(element).__mro__:
        found = klass.__dict__.get(name)
        if found is not None:
            if isinstance(found, property) and found.fget is not None:
                found.fget(element)
            return
