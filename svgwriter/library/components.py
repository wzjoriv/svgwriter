"""Components: browse them (``list``, ``get``, ``swatches``), make them (``@svg.component``) and redraw them (``Component``).

A component is an element class or a function that saved files remember: the file keeps the arguments next
to the plain SVG, and opening it calls the class or function again. The library's own shape classes
(``svg.paths.Star``) and layouts (``svg.VStack``) are components too, under the categories ``"shapes"`` and
``"layout"``.

Examples
--------
>>> import svgwriter as svg
>>> "star" in svg.components.list(), "star" in svg.components.list(category="shapes")
(True, True)
"""

from __future__ import annotations

import builtins
import inspect
import sys
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, ClassVar

from .._internal._component import COMPONENTS, FunctionComponent, component
from .._internal._presets import browsing
from ..model.elements import Group
from ..model.elements.core import Element

if TYPE_CHECKING:
    from typing_extensions import dataclass_transform

    from ..document import Document
else:

    def dataclass_transform(**_: Any) -> Any:
        return lambda cls: cls


__all__ = ["Component", "FunctionComponent", "categories", "component", "get", "list", "swatches"]

_UNSORTED = "other"
"""The category of components that declare none."""

_all, get, _sheet = browsing(COMPONENTS, __name__)


def list(category: str | None = None) -> builtins.list[str]:  # noqa: A001
    """Every component name, built-in and registered, alphabetically; or those of one category.

    Parameters
    ----------
    category : str, optional
        Only the components that declared this category (``"shapes"``). Defaults to None, all of them.

    Returns
    -------
    list of str
        The names.

    Examples
    --------
    >>> import svgwriter as svg
    >>> "vstack" in svg.components.list("layout"), "vstack" in svg.components.list("shapes")
    (True, False)
    """
    names = _all()
    if category is None:
        return names
    return [name for name in names if (COMPONENTS.category_of(name) or _UNSORTED) == category]


def categories() -> builtins.list[str]:
    """The categories components declared, alphabetically (``"other"`` for those without one).

    Returns
    -------
    list of str
        The category names.

    Examples
    --------
    >>> import svgwriter as svg
    >>> {"layout", "shapes"} <= set(svg.components.categories())
    True
    """
    return sorted({COMPONENTS.category_of(name) or _UNSORTED for name in _all()})


def swatches() -> Document:
    """A sheet of every component drawn from its example call, one section per category.

    Returns
    -------
    Document
        The sheet; a notebook shows it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.components.swatches().width > 0
    True
    """
    from .._internal._previews import registry_picture
    from ..document import Document

    margin, gap = 8.0, 16.0
    pictures = [registry_picture(COMPONENTS, names=list(name), title=name) for name in categories()]
    boxes = [picture.visual_bbox for picture in pictures]
    width = max(box.width for box in boxes) + 2 * margin
    height = sum(box.height for box in boxes) + gap * (len(boxes) - 1) + 2 * margin
    doc = Document(width, height)
    y = margin
    for picture, box in zip(pictures, boxes, strict=True):
        doc.add(picture)
        picture.translate(margin - box.x, y - box.y)
        y += box.height + gap
    return doc


def __getattr__(name: str) -> Any:
    """A component by name (``svg.components.star``); names with dots go through :func:`get`."""
    if name.startswith("_"):
        raise AttributeError(name)
    found = COMPONENTS.find(name)
    if found is None:
        raise COMPONENTS.missing(name)
    return found


def _annotations(cls: type) -> dict[str, Any]:
    """The class's own annotations, without evaluating them."""
    if sys.version_info >= (3, 14):
        import annotationlib

        return annotationlib.get_annotations(cls, format=annotationlib.Format.FORWARDREF)
    return dict(cls.__dict__.get("__annotations__", {}))


def _class_var(annotation: Any) -> bool:
    if isinstance(annotation, str):
        return annotation.replace("typing.", "").startswith("ClassVar")
    return annotation is ClassVar or getattr(annotation, "__origin__", None) is ClassVar


@dataclass_transform()
class Component(Group):
    """A group drawn from typed parameters: setting one draws it again, and saved files keep the new value.

    Declare the parameters as annotated class attributes (a default makes one optional) and draw the content
    in :meth:`draw`. The constructor takes the parameters in order or by name, plus presentation attributes
    by name. Assigning a parameter (``gauge.value = 70``) calls :meth:`redraw`.

    Parameters
    ----------
    *args
        The parameters, in the order they are declared.
    **kwargs
        Parameters by name, and presentation attributes of the group.

    Examples
    --------
    >>> import svgwriter as svg
    >>> class Gauge(svg.Component):
    ...     value: float = 50
    ...     width: float = 80
    ...
    ...     def draw(self):
    ...         return [svg.rect(0, 0, self.width, 8, fill="#ddd"),
    ...                 svg.rect(0, 0, self.width * self.value / 100, 8, fill="teal")]
    >>> gauge = Gauge(30)
    >>> gauge.value = 70
    >>> gauge[1].width, gauge.to_params()
    (56.0, {'value': 70, 'width': 80})

    Notes
    -----
    Edit the content through the parameters: children added by hand are replaced at the next redraw.
    """

    parameters: ClassVar[tuple[str, ...]] = ()
    """The parameter names, in constructor order."""
    defaults: ClassVar[dict[str, Any]] = {}
    """The default value of each optional parameter."""

    def __init_subclass__(cls, **kwargs: Any) -> None:
        names = [*cls.parameters]
        for name, annotation in _annotations(cls).items():
            if not name.startswith("_") and not _class_var(annotation) and name not in names:
                names.append(name)
        cls.parameters = tuple(names)
        defaults = dict(cls.defaults)
        defaults.update({name: cls.__dict__[name] for name in names if name in cls.__dict__})
        cls.defaults = defaults
        fields = []
        for name in names:
            default = defaults.get(name, inspect.Parameter.empty)
            if fields and fields[-1].default is not inspect.Parameter.empty and default is inspect.Parameter.empty:
                raise TypeError(f"{cls.__name__}: parameter {name!r} without a default follows one with a default")
            fields.append(inspect.Parameter(name, inspect.Parameter.POSITIONAL_OR_KEYWORD, default=default))
        fields.append(inspect.Parameter("kwargs", inspect.Parameter.VAR_KEYWORD))
        cls.__signature__ = inspect.Signature(fields)  # type: ignore[attr-defined]
        super().__init_subclass__(**kwargs)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        names = type(self).parameters
        if len(args) > len(names):
            raise TypeError(f"{type(self).__name__} takes {len(names)} parameters, got {len(args)}")
        values = dict(zip(names, args, strict=False))
        for name in names:
            if name in kwargs:
                if name in values:
                    raise TypeError(f"{type(self).__name__} got {name!r} twice")
                values[name] = kwargs.pop(name)
        defaults = type(self).defaults
        missing = [name for name in names if name not in values and name not in defaults]
        if missing:
            raise TypeError(f"{type(self).__name__} needs {', '.join(map(repr, missing))}")
        super().__init__(**kwargs)
        for name in names:
            object.__setattr__(self, name, values[name] if name in values else defaults[name])
        self.redraw()

    def __setattr__(self, name: str, value: Any) -> None:
        if name in type(self).parameters:
            object.__setattr__(self, name, value)
            self.redraw()
            return
        super().__setattr__(name, value)

    def draw(self) -> Element | Iterable[Element] | None:
        """The content, from the parameters: an element, several, or None after adding them with ``self.add``.

        Returns
        -------
        Element or iterable of Element or None
            What to put in the group.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Dot(svg.Component):
        ...     r: float = 4
        ...
        ...     def draw(self):
        ...         return svg.circle(0, 0, self.r)
        >>> Dot(r=6)[0].r
        6.0
        """
        return None

    def redraw(self) -> None:
        """Replace the content with what :meth:`draw` returns now.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Dot(svg.Component):
        ...     r: float = 4
        ...
        ...     def draw(self):
        ...         return svg.circle(0, 0, self.r)
        >>> dot = Dot()
        >>> dot.clear()
        >>> dot.redraw()
        >>> len(dot)
        1
        """
        self.clear()
        drawn = self.draw()
        if drawn is None:
            return
        if isinstance(drawn, Element) or not isinstance(drawn, Iterable):
            self.add(drawn)
        else:
            for child in drawn:
                self.add(child)

    def to_params(self) -> dict[str, Any]:
        """The current parameters (saved in files).

        Returns
        -------
        dict
            Parameter names and values.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Dot(svg.Component):
        ...     r: float = 4
        ...
        ...     def draw(self):
        ...         return svg.circle(0, 0, self.r)
        >>> Dot(9).to_params()
        {'r': 9}
        """
        return {name: self.__dict__[name] for name in type(self).parameters}


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
