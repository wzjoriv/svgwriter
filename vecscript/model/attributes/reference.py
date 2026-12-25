"""
IRI references: ``#id`` and ``url(#id)``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ..._internal._constants import DEFAULT_PRECISION, SAME_DEFINITION
from ..._internal._pictured import Pictured
from ._constants import FUNC_IRI_RE

if TYPE_CHECKING:
    from ..elements.core import Element

__all__ = ["IRI", "FuncIRI", "parse_func_iri"]


@dataclass(frozen=True, eq=False)
class IRI:
    """A plain IRI, local (``#id``) or external.

    ``element`` is the referenced element when the IRI was made from one; it
    lets documents put unplaced definitions into ``<defs>`` automatically.

    Two references are equal when they point at the same thing: the same element when both know it, else
    the same :attr:`current` text. A definition counts as the equal one a document put in its place, and a
    document's copy of a definition shared with another document as that definition. So a reference made
    before its element was renamed, or merged with an equal one, equals one made after.

    Parameters
    ----------
    target : str
        The reference text, such as ``"#grad"`` or ``"image.svg#icon"``.
    element : Element, optional
        The referenced element, if known. Defaults to None.

    See Also
    --------
    FuncIRI : The ``url(...)`` form.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.attributes import IRI
    >>> str(IRI.local("grad"))
    '#grad'
    >>> glow = vs.LinearGradient(id="glow")
    >>> before = glow.iri
    >>> glow.id = "shine"
    >>> before == glow.iri, before == IRI.local("shine")
    (True, True)
    """

    target: str
    element: Element | None = field(default=None, repr=False)

    def __eq__(self, other: object) -> bool:
        if type(other) is not type(self):
            return NotImplemented
        assert isinstance(other, IRI)
        if self.element is not None and other.element is not None:
            return _meant(self.element) is _meant(other.element)
        return self.current == other.current

    def __hash__(self) -> int:
        return hash((type(self), self.target.partition("#")[0]))

    def __vecscript__(self) -> Any:
        """The referenced element, or a dashed placeholder when it is not known (``doc.add(iri)``, notebook display)."""
        from ..._internal._handle_previews import reference_picture

        return reference_picture(self.current, self.element)

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_

    @classmethod
    def local(cls, element_id: str) -> IRI:
        """Return a reference to an element of the same document.

        Parameters
        ----------
        element_id : str
            The target's ``id``, without ``#``.

        Returns
        -------
        IRI
            An IRI of the form ``#id``.

        Examples
        --------
        >>> from vecscript.model.attributes import IRI
        >>> IRI.local("a").target
        '#a'
        """
        return cls("#" + element_id)

    @property
    def fragment(self) -> str | None:
        """The part after ``#``, or ``None`` when there is no fragment.

        Examples
        --------
        >>> from vecscript.model.attributes import IRI
        >>> IRI("image.svg#icon").fragment
        'icon'
        >>> IRI("image.svg").fragment is None
        True
        """
        _, sep, fragment = self.target.partition("#")
        return fragment if sep else None

    @property
    def current(self) -> str:
        """The target text, following the referenced element's id when it has changed since.

        Examples
        --------
        >>> import vecscript as vs
        >>> dot = vs.circle(0, 0, 1, id="a")
        >>> ref = dot.iri
        >>> dot.id = "b"
        >>> ref.current
        '#b'
        """
        element = self.element
        if element is not None and element.id is not None and self.target.startswith("#"):
            return "#" + element.id
        return self.target

    def svg_value(self, precision: int = DEFAULT_PRECISION) -> str:
        """Serialize the reference as attribute text.

        Parameters
        ----------
        precision : int, optional
            Unused; accepted for a uniform interface. Defaults to the library default precision.

        Returns
        -------
        str
            The IRI text.

        Examples
        --------
        >>> from vecscript.model.attributes import IRI
        >>> IRI.local("a").svg_value()
        '#a'
        """
        return self.current

    def __str__(self) -> str:
        return self.svg_value()


@dataclass(frozen=True, eq=False)
class FuncIRI(IRI):
    """A functional IRI, ``url(...)``, as used by paint and filter.

    Takes the same parameters as `IRI`.

    See Also
    --------
    parse_func_iri : Parse ``url(...)`` text.

    Examples
    --------
    >>> from vecscript.model.attributes import FuncIRI
    >>> str(FuncIRI("#grad"))
    'url(#grad)'
    """

    def svg_value(self, precision: int = DEFAULT_PRECISION) -> str:
        """Serialize the reference as ``url(...)`` text.

        Parameters
        ----------
        precision : int, optional
            Unused; accepted for a uniform interface. Defaults to the library default precision.

        Returns
        -------
        str
            The IRI wrapped in ``url()``.

        Examples
        --------
        >>> from vecscript.model.attributes import FuncIRI
        >>> FuncIRI("#grad").svg_value()
        'url(#grad)'
        """
        return f"url({self.current})"


def parse_func_iri(text: str) -> FuncIRI | None:
    """Parse ``url(...)`` text into a `FuncIRI`.

    Parameters
    ----------
    text : str
        Text such as ``"url(#grad)"``; quotes inside the parentheses are removed.

    Returns
    -------
    FuncIRI or None
        The reference, or ``None`` when the text is not a ``url(...)`` value.

    Examples
    --------
    >>> from vecscript.model.attributes import parse_func_iri
    >>> parse_func_iri("url(#a)")
    FuncIRI(target='#a')
    >>> parse_func_iri("red") is None
    True
    """
    match = FUNC_IRI_RE.match(text)
    return FuncIRI(match.group(2)) if match else None


def _meant(element: Element) -> Element:
    """The definition *element* is taken as: itself, the equal one standing in for it, or a shared copy's source."""
    seen = {id(element)}
    while (taken := element.__dict__.get(SAME_DEFINITION)) is not None and id(taken) not in seen:
        seen.add(id(taken))
        element = taken
    return element
