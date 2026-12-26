"""
The error classes, defined here so private modules can raise them; ``vecscript.errors`` is their home.
"""

from __future__ import annotations

import difflib

__all__ = [
    "ClipboardError",
    "ComponentWarning",
    "DiagramToolError",
    "DuplicateIdWarning",
    "ExportLossWarning",
    "FFmpegError",
    "FFmpegNotFoundError",
    "FollowCycleError",
    "FollowWarning",
    "HostError",
    "LayoutOverflowWarning",
    "OfficeExtraError",
    "OtherDocumentError",
    "PathSyntaxError",
    "ProjectError",
    "RelativeLengthError",
    "SvgParseError",
    "SceneError",
    "ThemeError",
    "UnknownAttributeError",
    "UnknownKeywordError",
    "UnknownMemberError",
    "UnknownNameError",
]


class UnknownNameError(KeyError, ValueError):
    """A name that no registry entry has; the message suggests the closest names and what adds one.

    It is a ``KeyError`` (a failed lookup) and a ``ValueError`` (a bad argument value). It is not an
    ``AttributeError``, so a property that looks a name up does not vanish into ``getattr(obj, name,
    default)``; a name read as an attribute (``vs.icons.hart``, ``element.effect.neonn``) raises the
    :class:`UnknownMemberError` subclass, which is one.

    Examples
    --------
    >>> import vecscript as vs
    >>> isinstance(vs.errors.UnknownNameError("x"), (KeyError, ValueError)), isinstance(
    ...     vs.errors.UnknownNameError("x"), AttributeError)
    (True, False)
    """

    __module__ = "vecscript.errors"

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else ""


class UnknownMemberError(UnknownNameError, AttributeError):
    """An unknown name read as an attribute of a catalog (``vs.icons.hart``, ``element.effect.neonn``).

    It is an :class:`UnknownNameError` and an ``AttributeError``, so ``hasattr`` and ``getattr`` with a
    default treat the name as missing.

    Examples
    --------
    >>> import vecscript as vs
    >>> hasattr(vs.icons, "hart"), hasattr(vs.icons, "heart")
    (False, True)
    >>> try:
    ...     vs.icons.hart
    ... except vs.errors.UnknownNameError as error:
    ...     print(type(error).__name__, "did you mean" in str(error))
    UnknownMemberError True
    """

    __module__ = "vecscript.errors"


class UnknownAttributeError(AttributeError):
    """An attribute that is neither a Python member nor a known SVG attribute.

    The "did you mean" suggestion is computed only when the message is shown,
    so ``getattr(element, name, default)`` stays cheap.

    Parameters
    ----------
    owner : str
        The class name of the element.
    name : str
        The attribute that was requested.
    members : type, optional
        The class whose public members are suggested too. Defaults to None.

    Examples
    --------
    >>> import vecscript as vs
    >>> try:
    ...     vs.rect(0, 0, 1, 1).widht
    ... except AttributeError as error:
    ...     print("did you mean 'width'?" in str(error))
    True
    >>> try:
    ...     vs.text("A").fade_out()
    ... except AttributeError as error:
    ...     print(str(error).split(": ", 1)[1])
    fade_out is an animation; use element.animate.fade_out(...)
    >>> try:
    ...     vs.text("A").text = "B"
    ... except AttributeError as error:
    ...     print(error)
    Text has no attribute 'text'; use 'text_content' to read or set it
    >>> try:
    ...     vs.rect(0, 0, 1, 1).move_to(5, 5)
    ... except AttributeError as error:
    ...     print(error)
    Rect has no method 'move_to'; use place(...) to move it
    >>> try:
    ...     vs.rect(0, 0, 1, 1).move(5, 5)
    ... except AttributeError as error:
    ...     print(error)
    Rect has no method 'move'; use translate(...) to move it
    """

    __module__ = "vecscript.errors"

    def __init__(self, owner: str, name: str, members: type | None = None) -> None:
        super().__init__(name)
        self.owner = owner
        self.attribute = name
        self.members = members

    def __str__(self) -> str:
        from ._constants import MEMBER_HINTS, METHOD_HINTS, SUGGESTIONS
        from ._presets import KINDS

        member = MEMBER_HINTS.get(self.attribute)
        if member is not None and hasattr(self.members, member):
            return f"{self.owner} has no attribute {self.attribute!r}; use {member!r} to read or set it"
        method = METHOD_HINTS.get(self.attribute)
        if method is not None and hasattr(self.members, method):
            return f"{self.owner} has no method {self.attribute!r}; use {method}(...) to move it"

        presets = KINDS["animation"].list()
        if self.attribute in presets:
            return (f"{self.owner} has no attribute {self.attribute!r}: {self.attribute} is an animation; "
                    f"use element.animate.{self.attribute}(...)")
        methods = [m for m in dir(self.members) if not m.startswith("_")] if self.members is not None else []
        hint = [m for m in methods if m.startswith(self.attribute)][:SUGGESTIONS] or difflib.get_close_matches(
            self.attribute, [*methods, *_python_names(), *presets], n=1)
        hint = [f"animate.{name}" if name in presets else name for name in hint]
        suggestion = f"; did you mean {' or '.join(map(repr, hint))}?" if hint else ""
        return (f"{self.owner} has no attribute {self.attribute!r}{suggestion} "
                "(unlisted SVG attributes: element.set(name, value))")


class UnknownKeywordError(UnknownAttributeError, TypeError):
    """An unknown keyword argument (likely a typo); custom attributes go in ``attributes={...}``.

    Parameters
    ----------
    owner : str
        The class name of the element.
    name : str
        The keyword that was given.

    Examples
    --------
    >>> import vecscript as vs
    >>> try:
    ...     vs.rect(0, 0, 1, 1, widht=3)
    ... except TypeError as error:
    ...     print(type(error).__name__)
    UnknownKeywordError
    """

    __module__ = "vecscript.errors"

    def __str__(self) -> str:
        own = _parameter_names(self.members)
        hint = difflib.get_close_matches(self.attribute, own, n=1) or difflib.get_close_matches(
            self.attribute, _python_names(), n=1, cutoff=_COMPONENT_CUTOFF if _is_component(self.members) else 0.6)
        suggestion = f"; did you mean {hint[0]!r}?" if hint else ""
        return (f"{self.owner}() got an unknown attribute keyword {self.attribute!r}{suggestion} "
                "(custom attributes: attributes={...} or data_* keywords)")


_COMPONENT_CUTOFF = 0.7
"""How close an SVG attribute name must be to a component's unknown keyword to be suggested (difflib's ratio)."""


def _is_component(cls: type | None) -> bool:
    from ._component import component_class

    return cls is not None and component_class(cls) is not None


def _parameter_names(cls: type | None) -> list[str]:
    """The keywords *cls*'s constructor names (a component's parameters), without ``self`` and catch-alls."""
    if cls is None:
        return []
    import inspect

    from ._component_state import constructor_signature

    names: list[str] = list(getattr(cls, "parameters", ()))
    try:
        signature = constructor_signature(cls)
    except (TypeError, ValueError):
        return names
    return names + [name for name, parameter in signature.parameters.items() if not name.startswith("_")
                    and parameter.kind not in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)]


def _python_names() -> list[str]:
    from ..model.attributes.names import KNOWN_ATTRIBUTES, py_name

    return sorted({py_name(name) for name in KNOWN_ATTRIBUTES})


class SvgParseError(ValueError):
    """Malformed SVG input or, when strict, unsupported content.

    Examples
    --------
    >>> import vecscript as vs
    >>> try:
    ...     vs.io.parse("<svg")
    ... except vs.errors.SvgParseError:
    ...     print("malformed")
    malformed
    """

    __module__ = "vecscript.errors"


class PathSyntaxError(ValueError):
    """Malformed path data; records where in the text parsing failed.

    Parameters
    ----------
    message : str
        What went wrong.
    position : int
        Character offset of the error; also stored as the ``position`` attribute.

    Examples
    --------
    >>> import vecscript as vs
    >>> try:
    ...     vs.PathData("L1 1")
    ... except vs.errors.PathSyntaxError as error:
    ...     print(error)
    path data must start with a moveto at offset 0
    """

    __module__ = "vecscript.errors"

    def __init__(self, message: str, position: int) -> None:
        super().__init__(f"{message} at offset {position}")
        self.position = position


class HostError(RuntimeError):
    """An action run from another application (an Inkscape extension, ...) that failed; the message is for its user.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.tools import host
    >>> try:
    ...     host.parse_options("dpi")
    ... except vs.errors.HostError as error:
    ...     print(error)
    option 'dpi' needs the form name=value
    """


class ThemeError(ValueError):
    """A theme that cannot be resolved: an unknown role or reference, a cycle, or a malformed value.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme import Palette
    >>> try:
    ...     Palette({"a": "{palette.b}"})
    ... except vs.errors.ThemeError as error:
    ...     print(error)
    palette.a: unknown reference {palette.b}
    """

    __module__ = "vecscript.errors"


class ExportLossWarning(UserWarning):
    """What a format could not keep, said once per export: effects drawn as images, things dropped.

    One warning lists every loss of the export, grouped and counted, so a filter ``warnings.filterwarnings(
    "ignore", category=vs.errors.ExportLossWarning)`` silences exactly these reports.

    Examples
    --------
    >>> import warnings
    >>> import vecscript as vs
    >>> doc = vs.Document(20, 20)
    >>> _ = doc.rect(0, 0, 10, 10, id="b").interact.hover(fill="red")
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     _ = doc.export("pdf")
    >>> [str(w.message) for w in caught if w.category is vs.errors.ExportLossWarning]
    ['pdf: 1 hover interaction dropped (resting state)']
    """

    __module__ = "vecscript.errors"


class ComponentWarning(UserWarning):
    """A component that could not be saved or opened as itself, so plain SVG was used instead.

    The drawing is never lost: the plain elements show exactly what was saved. The message says which class
    it was and what brings it back (usually importing the module that defines it).

    Examples
    --------
    >>> import warnings
    >>> import vecscript as vs
    >>> text = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:vecscript="https://wzjoriv.github.io/vecscript/ns/2">'
    ...         '<g vecscript:component="missing.Badge" vecscript:params="{}"/></svg>')
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     doc = vs.Document.from_string(text)
    >>> type(doc[0]).__name__, caught[0].category.__name__
    ('Group', 'ComponentWarning')
    """

    __module__ = "vecscript.errors"


class DuplicateIdWarning(UserWarning):
    """An added element carries an id that another element of the document already holds.

    The file then holds the id twice, and ``#id`` references and ``get_element_by_id`` find the first. A copy
    (``el.copy()``) gets a fresh id by itself; elements made with ``id=`` keep theirs as given.

    Examples
    --------
    >>> import warnings
    >>> import vecscript as vs
    >>> doc = vs.Document(20, 20)
    >>> _ = doc.rect(0, 0, 5, 5, id="tile")
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     _ = doc.circle(10, 10, 4, id="tile")
    >>> caught[0].category.__name__, str(caught[0].message)
    ('DuplicateIdWarning', "id 'tile' is already held by a <rect>, so the document holds it twice and #tile finds the first; give the <circle> another id")
    """

    __module__ = "vecscript.errors"


class LayoutOverflowWarning(UserWarning):
    """Children of a layout with a fixed width or height that need more room than it has, said once per layout.

    The children still draw, past the layout's edge (reaching into the padding is not overflow, and a clipped
    layout stays quiet). A layout warns once it is in a document, where its text has the theme's sizes. The
    message names the layout, the size the children
    need and the size it was given; shrink or wrap the children, lower the gap, or give the layout more room.

    Examples
    --------
    >>> import warnings
    >>> import vecscript as vs
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     row = vs.Document(100, 20).add(vs.HStack(vs.rect(0, 0, 30, 10), vs.rect(0, 0, 30, 10), width=50))
    ...     _ = row.bbox
    >>> print(caught[0].message)
    HStack overflows its width: the children need 60 but it is 50
    """

    __module__ = "vecscript.errors"


class FollowCycleError(ValueError):
    """Elements set to follow each other in a loop (a kept placement or connector that ends up following itself).

    Examples
    --------
    >>> import vecscript as vs
    >>> doc = vs.Document(100, 40)
    >>> a, b = doc.rect(0, 0, 10, 10), doc.rect(40, 0, 10, 10)
    >>> _ = b.align(a, "center_left", to="center_right", keep=True)
    >>> try:
    ...     _ = a.align(b, "center_left", to="center_right", keep=True)
    ... except vs.errors.FollowCycleError as error:
    ...     print(error)
    <rect> follows itself through <rect>; drop keep=True on one of them
    """

    __module__ = "vecscript.errors"


class FollowWarning(UserWarning):
    """Something an element follows (a connector's end, a kept placement's target) left its document.

    The follower stays where it was drawn last; give it a new end or place it again.

    Examples
    --------
    >>> import warnings
    >>> import vecscript as vs
    >>> doc = vs.Document(100, 40)
    >>> a, b = doc.rect(0, 0, 10, 10), doc.rect(40, 0, 10, 10)
    >>> wire = doc.line(a, b)
    >>> doc.remove(b)
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     _ = doc.to_string()
    >>> caught[0].category.__name__
    'FollowWarning'
    """

    __module__ = "vecscript.errors"


class OtherDocumentError(ValueError):
    """An element added to one document while it already lives in another; add a clone instead.

    Definitions (gradients, filters, markers, ...) are shared between documents by reference, but a
    drawn element lives in one place.

    Examples
    --------
    >>> import vecscript as vs
    >>> first, second = vs.Document(10, 10), vs.Document(10, 10)
    >>> dot = first.circle(5, 5, 2)
    >>> try:
    ...     second.add(dot)
    ... except vs.errors.OtherDocumentError as error:
    ...     print(error)
    <circle> is already in another document; add circle.clone() for a copy, or remove it from the other document first
    """

    __module__ = "vecscript.errors"


class RelativeLengthError(ValueError):
    """A percentage length read where there is no viewport to resolve it against.

    Percentages resolve against the nearest sized viewport: a ``Document`` or nested ``<svg>`` with a
    ``width`` and ``height`` or a ``viewBox``. A detached element, or one in an auto-sized document, has
    none. Box properties (``bbox`` and the rest) return None for such elements instead of raising.

    Examples
    --------
    >>> import vecscript as vs
    >>> try:
    ...     vs.rect(0, 0, "50%", 10).to_path()
    ... except vs.errors.RelativeLengthError as error:
    ...     print(error)
    50% needs a viewport to resolve against; add the element to a document with a width and height (or a viewBox), or give an absolute length
    """

    __module__ = "vecscript.errors"


class SceneError(ValueError):
    """A source defines no scene, or no scene with a requested name.

    Examples
    --------
    >>> import vecscript as vs
    >>> issubclass(vs.errors.SceneError, ValueError)
    True
    """

    __module__ = "vecscript.errors"


class FFmpegNotFoundError(RuntimeError):
    """``ffmpeg`` is not installed or not on ``PATH``."""

    __module__ = "vecscript.errors"


class FFmpegError(RuntimeError):
    """``ffmpeg`` ran but failed; the message carries the exit status and the tail of its error output."""

    __module__ = "vecscript.errors"


class ProjectError(ValueError):
    """A project file is missing or invalid, or its entry cannot be loaded; the message names the file.

    Examples
    --------
    >>> import vecscript as vs
    >>> issubclass(vs.errors.ProjectError, ValueError)
    True
    """

    __module__ = "vecscript.errors"


class DiagramToolError(RuntimeError):
    """A diagram tool (Graphviz, Mermaid, PlantUML, D2, LaTeX) is missing or rejected the input."""

    __module__ = "vecscript.errors"


class OfficeExtraError(ImportError):
    """The library for an Office format is not installed (``pip install "vecscript[office]"``)."""

    __module__ = "vecscript.errors"


class ClipboardError(RuntimeError):
    """The system clipboard can't be used: no display, no clipboard program, or another program holds it.

    Examples
    --------
    >>> import vecscript as vs
    >>> issubclass(vs.errors.ClipboardError, RuntimeError)
    True
    """

    __module__ = "vecscript.errors"
