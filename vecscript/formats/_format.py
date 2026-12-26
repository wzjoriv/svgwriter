"""
File formats: one class per format declares its name, extensions and how it reads and writes documents.
"""

from __future__ import annotations

import difflib
import functools
import importlib
import inspect
import os
import sys
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, Final, cast

from .._internal._constants import SUGGESTIONS
from .._internal._keywords import Rename, renamed_keyword
from .._internal._losses import reported, reporting
from .._internal._registry import Registry, owner_of
from ..errors import UnknownNameError
from ._constants import (
    DEFAULT_PAGE_OPTION,
    DEFAULT_PRIORITY,
    DOCUMENT_MODULE,
    EXTENSION_DOT,
    OPTION_REFERENCE,
    READ_REPORT,
    SNIFF_PREVIEW,
    WAYS,
)

if TYPE_CHECKING:
    from ..document import Document

__all__ = ["FORMATS", "Format", "FormatRegistry"]

OptionLimit = tuple[float | None, float | None] | tuple[str, ...]
"""A closed range ``(low, high)`` (None for no bound) or the allowed strings of an option."""


def _keywords(function: Callable[..., Any]) -> list[str]:
    """The options of *function*: its keyword-only parameters and those with a default (a class gives its constructor's)."""
    return [name for name, parameter in inspect.signature(function).parameters.items()
            if parameter.kind is inspect.Parameter.KEYWORD_ONLY
            or (parameter.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD and parameter.default is not parameter.empty)]


def _takes_any(function: Callable[..., Any]) -> bool:
    return any(parameter.kind is inspect.Parameter.VAR_KEYWORD
               for parameter in inspect.signature(function).parameters.values())


def _expand(declared: Iterable[str]) -> list[str]:
    """Option names, with each ``"module:object"`` reference replaced by the keyword-only parameters of the object."""
    names: list[str] = []
    for entry in declared:
        if OPTION_REFERENCE in entry:
            module, _, attribute = entry.partition(OPTION_REFERENCE)
            names += _keywords(getattr(importlib.import_module(module), attribute))
        else:
            names.append(entry)
    return names


def _limit_error(format: str, name: str, value: Any, limit: OptionLimit) -> str | None:
    """Why *value* breaks *limit*, or None when it keeps it."""
    if all(isinstance(bound, str) for bound in limit):
        if value in limit:
            return None
        close = difflib.get_close_matches(str(value), [str(choice) for choice in limit], n=1)
        hint = f"; did you mean {close[0]!r}?" if close else ""
        return f"{format}: {name} must be {' or '.join(map(repr, limit))}, not {value!r}{hint}"
    low, high = cast("tuple[float | None, float | None]", limit)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return f"{format}: {name} must be a number, not {value!r}"
    if (low is None or value >= low) and (high is None or value <= high):
        return None
    span = (f"from {low:g} to {high:g}" if low is not None and high is not None
            else f"at least {low:g}" if low is not None else f"at most {high:g}")
    return f"{format}: {name} must be {span}, not {value!r}"


def _checked(method: Any, way: str) -> Callable[..., Any]:
    """Wrap a format's *way* method (plain, or a ``staticmethod``) so it checks its options first and, reading,
    that it gave documents."""
    function = method.__func__ if isinstance(method, staticmethod) else method

    @functools.wraps(function)
    def wrapper(self: Format, data: Any, /, **options: Any) -> Any:
        self.check_options(options, way if way in WAYS else "read")
        result = function(data, **options) if isinstance(method, staticmethod) else function(self, data, **options)
        if way != "write":
            _check_documents(self.name, way, result)
        return result

    if isinstance(method, staticmethod):
        signature = inspect.signature(function)
        itself = inspect.Parameter("self", inspect.Parameter.POSITIONAL_OR_KEYWORD)
        wrapper.__signature__ = signature.replace(parameters=[itself, *signature.parameters.values()])  # type: ignore[attr-defined]
    return wrapper


def _check_documents(format: str, way: str, result: Any) -> None:
    """Raise TypeError unless *result* of a format's *way* method is a document or a list of documents.

    A reader that made a document imported the document module, so the class is looked up, not imported.
    """
    document = getattr(sys.modules.get(DOCUMENT_MODULE), "Document", None)
    items = result if isinstance(result, list) else [result]
    if document is not None and all(isinstance(item, document) for item in items):
        return
    raise TypeError(f"the {format} format's {way}() returned {type(result).__name__}, not a Document "
                    "(or a list of them for every page)")


def _reading(method: Any, name: str) -> Any:
    """Wrap a format's ``read`` (plain, or a ``staticmethod``) so what it could not keep is reported once."""
    function = method.__func__ if isinstance(method, staticmethod) else method

    @functools.wraps(function)
    def wrapper(*args: Any, **options: Any) -> Any:
        with reporting(READ_REPORT.format(name=name)):
            return function(*args, **options)

    return staticmethod(wrapper) if isinstance(method, staticmethod) else wrapper


def _endings(path: str) -> list[str]:
    """Every extension *path* ends with, longest first: ``"a.sprite.svg"`` gives ``.sprite.svg`` then ``.svg``."""
    parts = Path(path).name.split(EXTENSION_DOT)[1:]
    return [EXTENSION_DOT + EXTENSION_DOT.join(parts[start:]) for start in range(len(parts))]


def _extensions(values: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(e.lower() if e.startswith(EXTENSION_DOT) else EXTENSION_DOT + e.lower() for e in values)


class Format:
    """A file format: subclass it to add one, and :data:`FORMATS` finds it by name or extension.

    Declare the format in the class line and define :meth:`write`, :meth:`read` or both; the class registers
    itself when it is created, and ``doc.save``, ``doc.export``, ``Document.open`` and
    ``Document.from_string`` use it from then on.

    Parameters
    ----------
    name : str
        The format name, given as ``format=`` (stored lower-case).
    extensions : tuple of str, optional
        File extensions that select the format for reading and writing; when two formats list one, the
        format that lists it first wins (``.jpg``, ``.jpeg``). Defaults to ().
    read_extensions : tuple of str, optional
        Further extensions that select the format for reading only (``(".json",)``). Defaults to ().
    mime : str, optional
        The format's MIME type (``"image/png"``): ``vs.formats.get(mime=...)`` finds it, detection weighs
        it after the content, and the clipboard, uploads and previews use it. Defaults to None, none.
    mimes : tuple of str, optional
        Further MIME types the format is known by (``("image/x-icon",)``), found like `mime`. Defaults to ().
    binary : bool, optional
        Whether :meth:`write` returns ``bytes`` (otherwise ``str``). Defaults to True.
    raster : bool, optional
        Whether :meth:`read` gives a picture (one :class:`~vecscript.Image` per frame), so a pasted clip in
        the format becomes an ``vs.Image``. Defaults to False.
    multipage : bool, optional
        Whether :meth:`write` also takes a list of documents (one page or slide each) and :meth:`read`
        returns a list when its page option is None. Defaults to False.
    page_option : str, optional
        The option of :meth:`read` that picks one page of a multi-page file. Defaults to ``"page"``.
    interactive : bool, optional
        Whether written files keep hover interactions (SVG, HTML). Defaults to False: an export of a
        document with hover styles reports them dropped.
    animated : bool, optional
        Whether written files keep SMIL animation (SVG, HTML, PowerPoint, GIF). Defaults to False: an
        export of an animated document reports its animations dropped.
    timed : bool, optional
        Whether the format holds only time-based media (video), so a still document cannot be written
        unless the export is given a ``duration``. Defaults to False.
    links : bool, optional
        Whether written files keep hyperlinks (SVG, HTML, PDF, PowerPoint, Excalidraw, draw.io). Defaults to False:
        an export of a document with links reports them dropped.
    extension_options : dict of str to dict, optional
        Write options an extension implies, under any given explicitly: ``{".tex": {"standalone": True}}``
        makes ``doc.save("a.tex")`` write a full LaTeX document. Defaults to {}.
    replace : bool, optional
        Replace a format already registered under the name, a built-in one included. Defaults to False.
    write_options, read_options : tuple of str, optional
        Options :meth:`write` and :meth:`read` pass on through ``**options``, besides their own keyword-only
        parameters: names, or ``"module:function"`` references whose keyword-only parameters are the
        options (imported on the first check, so declaring them costs nothing). Defaults to (): a method
        that takes ``**options`` and declares none accepts any option unchecked.
    limits : dict of str to tuple, optional
        Allowed values by option: a closed range ``(low, high)`` (None for no bound) or a tuple of
        allowed strings. Defaults to {}.
    priority : int, optional
        Where :meth:`recognizes` comes in content detection: higher is asked first, so a specific signature
        beats a loose heuristic. Built-in binary signatures use 100, markup 80, TeX 60, diagram languages 40,
        D2 -10 and Markdown -100. Defaults to 0.

    Attributes
    ----------
    description : str
        The first line of the class docstring, else of the :meth:`write` (or :meth:`read`) docstring.
    mime : str or None
        The MIME type, as declared.
    mimes : tuple of str
        Every MIME type the format is known by, `mime` first.

    See Also
    --------
    FORMATS : Every format by name.

    Notes
    -----
    A class line without ``name=`` makes a base class for formats that share code, not a format.

    Every call of :meth:`write` and :meth:`read` checks its options first (:meth:`check_options`): an
    unknown one raises a ``TypeError`` naming the format, the closest option and every option, and a
    value outside its ``limits`` a ``ValueError``. A class attribute ``renamed_options`` maps options of
    earlier versions to their current names (or ``(name, convert)`` pairs, as for components); using one raises a
    ``TypeError`` naming the current one. A class attribute ``refused_options`` maps options the format knows of
    but cannot honor to the reason (``{"icc": "cannot embed an ICC profile; use png, jpeg or tiff"}``); using
    one raises a ``ValueError`` saying why, rather than calling it a typo.

    A readable format that defines :meth:`recognizes` is found from content alone: ``vs.formats.detect``,
    ``Document.open`` on a file with no or the wrong extension, and ``Document.from_string`` without a format.

    Examples
    --------
    >>> import vecscript as vs
    >>> class Count(vs.formats.Format, name="count", extensions=(".count",), binary=False):
    ...     \"\"\"The number of top-level elements.\"\"\"
    ...     def write(self, document, **options):
    ...         return str(len(document))
    ...     def read(self, data, **options):
    ...         doc = vs.Document(10, 10)
    ...         for _ in range(int(data)):
    ...             doc.rect(0, 0, 1, 1)
    ...         return doc
    >>> doc = vs.Document(10, 10)
    >>> _ = doc.circle(5, 5, 2)
    >>> doc.export("count"), len(vs.Document.from_string("3", "count"))
    ('1', 3)
    >>> vs.formats.writer("tally.count").description
    'The number of top-level elements.'
    >>> _ = vs.registry.format.unregister("count")
    """

    name: ClassVar[str] = ""
    mime: ClassVar[str | None] = None
    mimes: ClassVar[tuple[str, ...]] = ()
    extensions: ClassVar[tuple[str, ...]] = ()
    read_extensions: ClassVar[tuple[str, ...]] = ()
    binary: ClassVar[bool] = True
    raster: ClassVar[bool] = False
    multipage: ClassVar[bool] = False
    page_option: ClassVar[str | None] = None
    interactive: ClassVar[bool] = False
    animated: ClassVar[bool] = False
    timed: ClassVar[bool] = False
    links: ClassVar[bool] = False
    extension_options: ClassVar[dict[str, dict[str, Any]]] = {}
    priority: ClassVar[int] = DEFAULT_PRIORITY
    limits: ClassVar[dict[str, OptionLimit]] = {}
    renamed_options: ClassVar[Mapping[str, Rename]] = {}
    refused_options: ClassVar[Mapping[str, str]] = {}
    _declared: ClassVar[dict[str, tuple[str, ...]]] = {}
    _signatures: ClassVar[dict[str, Callable[..., Any]]] = {}

    def __init_subclass__(cls, *, name: str | None = None, extensions: tuple[str, ...] = (),
                          read_extensions: tuple[str, ...] = (), binary: bool = True, multipage: bool = False,
                          page_option: str = DEFAULT_PAGE_OPTION, interactive: bool = False, animated: bool = False, timed: bool = False,
                          links: bool = False, replace: bool = False, priority: int = DEFAULT_PRIORITY,
                          extension_options: dict[str, dict[str, Any]] | None = None,
                          write_options: tuple[str, ...] = (), read_options: tuple[str, ...] = (),
                          limits: Mapping[str, OptionLimit] | None = None, mime: str | None = None,
                          mimes: tuple[str, ...] = (), raster: bool = False, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        if name is None:
            return
        cls.name = name.lower()
        known = tuple(dict.fromkeys(kind.lower() for kind in ((mime,) if mime else ()) + tuple(mimes)))
        for kind in known:
            if "/" not in kind:
                raise ValueError(f"format {cls.name}: a MIME type is type/subtype, not {kind!r}")
        cls.mime, cls.mimes = (known[0] if mime else None), known
        cls.interactive = interactive
        cls.animated = animated
        cls.timed = timed
        cls.links = links
        cls.priority = priority
        cls.limits = dict(limits or {})
        cls._declared = {"write": tuple(write_options), "read": tuple(read_options)}
        cls._signatures = {}
        for way in WAYS:
            method = cls.__dict__.get(way)
            if method is not None:
                cls._signatures[way] = method.__func__ if isinstance(method, staticmethod) else method
        if "write" in cls.__dict__:
            cls.write = _checked(reported(cls.__dict__["write"], cls.name, interactive, animated,  # type: ignore[method-assign]
                                          links), "write")
        if "read" in cls.__dict__:
            cls.read = _checked(_reading(cls.__dict__["read"], cls.name), "read")  # type: ignore[method-assign]
        if "open" in cls.__dict__:
            cls.open = _checked(_reading(cls.__dict__["open"], cls.name), "open")  # type: ignore[method-assign]
        cls.extensions = _extensions(extensions)
        cls.read_extensions = _extensions(read_extensions)
        cls.binary = binary
        cls.raster = raster
        cls.multipage = multipage
        cls.page_option = page_option if multipage else None
        cls.extension_options = {_extensions((ext,))[0]: dict(values) for ext, values in (extension_options or {}).items()}
        FORMATS.register(cls(), name=cls.name, replace=replace)

    @property
    def description(self) -> str:
        doc = type(self).__doc__ or (self.write.__doc__ if self.writable else self.read.__doc__) or ""
        lines = doc.strip().splitlines()
        return lines[0] if lines else ""

    def options_for(self, key: str | os.PathLike[str]) -> dict[str, Any]:
        """The write options the extension of *key* (a path, ``".tex"`` or ``"tex"``) implies; empty for a name.

        A path's longest matching extension counts, so ``"a.drawio.svg"`` gives what ``.drawio.svg`` implies.

        Parameters
        ----------
        key : str or os.PathLike
            What selected the format.

        Returns
        -------
        dict
            Options to apply under the caller's own.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.formats.get("tikz").options_for("figure.tex"), vs.formats.get("tikz").options_for("tikz")
        ({'standalone': True}, {})
        """
        lowered = os.fspath(key).lower()
        if Path(lowered).suffix:
            endings = _endings(lowered)
        else:
            endings = [lowered if lowered.startswith(EXTENSION_DOT) else EXTENSION_DOT + lowered]
        found = next((ending for ending in endings if ending in self.extension_options), None)
        return dict(self.extension_options.get(found, {})) if found else {}

    def option_names(self, way: str = "write") -> tuple[str, ...] | None:
        """The options :meth:`write` (or :meth:`read`) takes, or None when it passes any on unchecked.

        Parameters
        ----------
        way : {"write", "read"}, optional
            Which method. Defaults to "write".

        Returns
        -------
        tuple of str or None
            The option names in declaration order.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.formats.get("pdf").option_names("read")
        ('page',)
        >>> "quality" in vs.formats.get("jpeg").option_names()
        True
        """
        return _option_names(type(self), way)

    def check_options(self, options: Mapping[str, Any], way: str = "write") -> None:
        """Raise when *options* name an option :meth:`write` (or :meth:`read`) lacks or break its ``limits``.

        Parameters
        ----------
        options : mapping of str to Any
            The keyword options of one call.
        way : {"write", "read"}, optional
            Which method. Defaults to "write".

        Raises
        ------
        TypeError
            If an option is unknown; the message names the format, the closest option and every option.
            An option in ``renamed_options`` names its current spelling instead.
        ValueError
            If a value is outside its limit, or the option is one the format refuses (``refused_options``),
            with the reason.

        Examples
        --------
        >>> import vecscript as vs
        >>> try:
        ...     vs.formats.get("ico").check_options({"size": 32})
        ... except TypeError as error:
        ...     print(error)
        ico has no write option 'size'; did you mean 'sizes'? (ico write options: sizes, padding)
        >>> try:
        ...     vs.formats.get("jpeg").check_options({"quality": 500})
        ... except ValueError as error:
        ...     print(error)
        jpeg: quality must be from 0 to 100, not 500
        >>> try:
        ...     vs.formats.get("webp").check_options({"icc": "srgb"})
        ... except ValueError as error:
        ...     print(error)
        webp cannot embed an ICC profile; use one of png, jpeg or tiff
        """
        if not self.renamed_options.keys().isdisjoint(options):
            raise renamed_keyword(self.name, self.renamed_options, options)
        refused = next((name for name in options if name in self.refused_options), None)
        if refused is not None:
            raise ValueError(f"{self.name} {self.refused_options[refused]}")
        names = self.option_names(way)
        if names is not None:
            for name in options:
                if name not in names:
                    close = difflib.get_close_matches(name, names, n=SUGGESTIONS)
                    hint = f"; did you mean {' or '.join(map(repr, close))}?" if close else ""
                    other = WAYS[1 - WAYS.index(way)]
                    if name in (self.option_names(other) or ()):
                        hint = f"; {name} is a {other} option"
                    listing = f"{self.name} {way} options: {', '.join(names)}" if names else f"{self.name} takes no {way} options"
                    raise TypeError(f"{self.name} has no {way} option {name!r}{hint} ({listing})")
        for name, value in options.items():
            limit = self.limits.get(name)
            if limit is not None and value is not None:
                problem = _limit_error(self.name, name, value, limit)
                if problem is not None:
                    raise ValueError(problem)

    @property
    def readable(self) -> bool:
        """Whether the format defines :meth:`read`."""
        return type(self).read is not Format.read

    @property
    def writable(self) -> bool:
        """Whether the format defines :meth:`write`."""
        return type(self).write is not Format.write

    def recognizes(self, data: bytes) -> bool:
        """Whether *data* looks like this format, from its magic bytes or header; False unless overridden.

        Override it in a readable format so detection finds the format from content (see
        :meth:`FormatRegistry.detect`), or in a write-only one so reading its files says it is write-only. Look only at the head, never parse the whole file, and stay
        conservative: a false positive hides the right format.

        Parameters
        ----------
        data : bytes
            The file contents.

        Returns
        -------
        bool
            True when the content carries the format's signature.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.formats.get("pdf").recognizes(b"%PDF-1.7 ..."), vs.formats.get("pdf").recognizes(b"<svg/>")
        (True, False)
        """
        return False

    def read(self, data: bytes, **options: Any) -> Document | list[Document]:
        """Parse file contents into a document (a list of them for a multi-page file with no page chosen).

        Parameters
        ----------
        data : bytes
            The file contents.
        **options
            Format options.

        Returns
        -------
        Document or list of Document
            The document.
        """
        raise NotImplementedError(f"the {self.name} format cannot be read")

    def open(self, path: Path, **options: Any) -> Document | list[Document]:
        """Read the file at *path*: its bytes through :meth:`read`, unless the format overrides this.

        Override it in a format that reads from the file rather than its bytes: a video a decoder streams,
        or a file with companion files next to it. ``Document.open`` and ``Document.open_all`` call it (with
        the file already read once, for detection, when it is not overridden); :meth:`read` stays the way in
        for bytes (``Document.from_string``). It takes the read options.

        Parameters
        ----------
        path : pathlib.Path
            The file.
        **options
            Format options, as for :meth:`read`.

        Returns
        -------
        Document or list of Document
            The document, as :meth:`read` gives it.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.formats.get("video").opens_files, vs.formats.get("pdf").opens_files
        (True, False)
        """
        return self.read(Path(path).read_bytes(), **options)

    @property
    def opens_files(self) -> bool:
        """Whether the format overrides :meth:`open` to read from the file itself."""
        return type(self).open is not Format.open

    def write(self, document: Document | list[Document], **options: Any) -> bytes | str:
        """Serialize *document* (a list of documents for a multi-page format).

        Parameters
        ----------
        document : Document or list of Document
            What to write.
        **options
            Format options.

        Returns
        -------
        bytes or str
            The file contents: ``bytes`` when the format is binary.
        """
        raise NotImplementedError(f"the {self.name} format cannot be written")

    def __repr__(self) -> str:
        ways = "/".join(way for way, able in (("read", self.readable), ("write", self.writable)) if able)
        return f"<format {self.name} {' '.join(self.extensions)} ({ways})>"


@functools.cache
def _option_names(kind: type[Format], way: str) -> tuple[str, ...] | None:
    function = next((found._signatures[way] for found in kind.__mro__
                     if way in found.__dict__.get("_signatures", {})), None)
    if function is None:
        return ()
    declared = kind._declared.get(way, ())
    if _takes_any(function) and not declared:
        return None
    return tuple(dict.fromkeys([*_keywords(function), *_expand(declared)]))


class FormatRegistry(Registry[Format]):
    """The registry of :class:`Format` instances, with lookups by name, extension or file path.

    Examples
    --------
    >>> import vecscript as vs
    >>> vs.formats.writer("drawing.pdf").name, vs.formats.reader(".svgz").name
    ('pdf', 'svg')
    >>> {"svg", "png", "pdf"} <= set(vs.formats.writers()), "png" in vs.formats.readers()
    (True, True)
    >>> vs.formats.detect(b"\\x89PNG\\r\\n\\x1a\\n...").name
    'png'
    """

    def _owner(self, name: str, item: Format) -> str:
        """The class that defines the format, so a taken name points at the code to look at."""
        return owner_of(type(item))

    def writers(self) -> list[str]:
        """The names of the formats that write documents.

        Returns
        -------
        list of str
            The names, built-in ones first.
        """
        return [name for name in self.list() if self.get(name).writable]

    def readers(self) -> list[str]:
        """The names of the formats that read documents.

        Returns
        -------
        list of str
            The names, built-in ones first.
        """
        return [name for name in self.list() if self.get(name).readable]

    def writer(self, key: str | os.PathLike[str]) -> Format:
        """The format that writes a name, an extension (``".pdf"``, ``"pdf"``) or a file path.

        Parameters
        ----------
        key : str or path-like
            A format name, an extension, or a path whose extension selects the format.

        Returns
        -------
        Format
            The matching format.

        Raises
        ------
        UnknownNameError
            If no writable format matches; the message suggests the closest names.
        """
        return self._match(key, "write", lambda found: found.writable, lambda found: found.extensions)

    def reader(self, key: str | os.PathLike[str]) -> Format:
        """The format that reads a name, an extension (``".svg"``, ``"svg"``) or a file path.

        Parameters
        ----------
        key : str or path-like
            A format name, an extension, or a path whose extension selects the format.

        Returns
        -------
        Format
            The matching format.

        Raises
        ------
        UnknownNameError
            If no readable format matches; the message suggests the closest names.
        """
        return self._match(key, "read", lambda found: found.readable,
                           lambda found: found.extensions + found.read_extensions)

    def get(self, name: str | None = None, *, mime: str | None = None) -> Format:
        """The format registered as *name*, or the one known by the MIME type *mime*.

        Parameters
        ----------
        name : str, optional
            The registered name.
        mime : str, optional
            A MIME type instead (parameters such as ``;charset=utf-8`` are ignored): the format that declares
            it as its ``mime`` first, else one listing it in ``mimes``.

        Returns
        -------
        Format
            The format.

        Raises
        ------
        UnknownNameError
            If nothing has that name or MIME type; the message suggests the closest.
        TypeError
            If neither or both of *name* and *mime* are given.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.formats.get(mime="image/svg+xml").name, vs.formats.get(mime="image/x-icon").name
        ('svg', 'ico')
        """
        if (name is None) == (mime is None):
            raise TypeError("give a format name or mime=, not both")
        if name is not None:
            return super().get(name)
        found = self.find(mime=mime)
        if found is None:
            known = sorted({kind for each in map(super().get, self.list()) for kind in each.mimes})
            close = difflib.get_close_matches(_bare(mime), known, n=SUGGESTIONS)  # type: ignore[arg-type]
            hint = f"; did you mean {' or '.join(map(repr, close))}?" if close else ""
            raise UnknownNameError(f"no format has the MIME type {mime!r}{hint} (a Format declares mime= to add one)")
        return found

    def find(self, name: str | None = None, *, mime: str | None = None,  # type: ignore[override]
             plugins: bool = True) -> Format | None:
        """The format registered as *name*, or known by the MIME type *mime*; None when there is none.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.formats.find(mime="application/pdf").name, vs.formats.find(mime="x/none")
        ('pdf', None)
        """
        if mime is None:
            return None if name is None else super().find(name, plugins=plugins)
        wanted = _bare(mime)
        formats = [super(FormatRegistry, self).get(each) for each in self._names(plugins=plugins)]
        return (next((each for each in formats if each.mime == wanted), None)
                or next((each for each in formats if wanted in each.mimes), None))

    def detect(self, data: bytes, *, name: str | os.PathLike[str] | None = None,
               mime: str | None = None) -> Format | None:
        """The readable format of *data*: the one whose :meth:`~Format.recognizes` accepts it, else the one its
        MIME type or file name names.

        The content decides first, since a renamed file or a mislabeled upload is more likely than content
        that lies; *mime* (a clipboard slot, an upload's ``Content-Type``) comes next, then the extension of
        *name*. Opening files, pasting, dropped files, preview uploads and browser file inputs all choose this way.

        Parameters
        ----------
        data : bytes
            The contents.
        name : str or path-like, optional
            The file name or path the data came with. Defaults to None.
        mime : str, optional
            The MIME type the data came with. Defaults to None.

        Returns
        -------
        Format or None
            The format, or None when nothing recognizes the content and neither hint names a readable format.

        See Also
        --------
        identify : The same choice, raising instead of returning None.

        Notes
        -----
        Formats are asked in descending :attr:`~Format.priority`, then registration order, so a binary
        signature wins over a text heuristic. Plain text is never recognized from content: read it with
        ``format="text"``, or pass ``mime="text/plain"``.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.formats.detect(b"%PDF-1.7").name, vs.formats.detect(b"digraph { a -> b }").name
        ('pdf', 'dot')
        >>> vs.formats.detect(b"just words") is None
        True
        >>> vs.formats.detect(b"just words", mime="text/plain").name, vs.formats.detect(b"x", name="a.txt").name
        ('text', 'text')
        """
        readable = [found for found in map(super().get, self.list()) if found.readable]
        for found in sorted(readable, key=lambda found: -found.priority):
            if found.recognizes(data):
                return found
        if mime is not None:
            named = self.find(mime=mime)
            if named is not None and named.readable:
                return named
        if name is not None and Path(os.fspath(name)).suffix:
            try:
                return self.reader(name)
            except UnknownNameError:
                return None
        return None

    def identify(self, data: bytes, *, name: str | os.PathLike[str] | None = None,
                 mime: str | None = None) -> Format:
        """The readable format of *data*, like :meth:`detect`, but raising when there is none.

        Parameters
        ----------
        data : bytes
            The contents.
        name : str or path-like, optional
            The file name or path the data came with. Defaults to None.
        mime : str, optional
            The MIME type the data came with. Defaults to None.

        Returns
        -------
        Format
            The format.

        Raises
        ------
        UnknownNameError
            If nothing recognizes the content and neither hint names a readable format; the message says what
            the data looks like and lists the readers.

        See Also
        --------
        detect : The same choice, returning None when there is no format.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.formats.identify(b"%PDF-1.7").name, vs.formats.identify(b"x", name="a.txt").name
        ('pdf', 'text')
        """
        found = self.detect(data, name=name, mime=mime)
        if found is not None:
            return found
        from ._sniff import text_head

        written = next((other for other in map(self.get, self.list()) if not other.readable and other.recognizes(data)),
                       None)
        if written is not None:
            raise UnknownNameError(f"the data is {written.name}, a write-only format: no format reads it "
                                   f"(vs.formats.readers() lists those that can)")
        if text_head(data) is None:
            hint = "binary data no reader recognizes"
        else:
            hint = "text with no known signature; format='text' or format='markdown' reads it as lines"
        raise UnknownNameError(f"cannot tell the format of data starting {data[:SNIFF_PREVIEW]!r} ({hint}); pass "
                               f"format= with one of {', '.join(self.readers())}")

    def _match(self, key: str | os.PathLike[str], way: str, able: Callable[[Format], bool],
               extensions: Callable[[Format], tuple[str, ...]]) -> Format:
        """The format *able* to handle *key*: by name, then by its own extension, then by any extension."""
        text = os.fspath(key)
        lowered = text.lower()
        path_like = bool(Path(lowered).suffix) or os.sep in lowered
        suffix = Path(lowered).suffix or (lowered if lowered.startswith(EXTENSION_DOT) else EXTENSION_DOT + lowered)
        candidates: list[Format] = []
        for plugins in (False, True):
            named = None if path_like else self.find(lowered, plugins=plugins)
            if named is not None and able(named):
                return named
            candidates = [found for found in map(self.get, self._names(plugins=plugins)) if able(found)]
            for ending in _endings(lowered) if path_like else [suffix]:
                for primary in (True, False):
                    for found in candidates:
                        if ending in (found.extensions[:1] if primary else extensions(found)):
                            return found
        one_way = self._one_way(lowered, suffix, path_like, way)
        if one_way is not None:
            raise UnknownNameError(f"the {one_way.name} format is {'write' if way == 'read' else 'read'}-only: no "
                                   f"format can {way} {text!r} (vs.formats.{'readers' if way == 'read' else 'writers'}"
                                   "() lists those that can)")
        names = sorted({found.name for found in candidates} | {e for found in candidates for e in extensions(found)})
        close = difflib.get_close_matches(suffix if path_like else lowered, names, n=SUGGESTIONS)
        hint = f"; did you mean {' or '.join(map(repr, close))}?" if close else ""
        listing = "readers" if way == "read" else "writers"
        raise UnknownNameError(f"no format can {way} {text!r}{hint} (vs.formats.{listing}() lists them)")


    def _one_way(self, lowered: str, suffix: str, path_like: bool, way: str) -> Format | None:
        """The format named by, or owning the extension of, a key that handles only the other *way*."""
        for found in map(self.get, self.list()):
            if found.readable if way == "read" else found.writable:
                continue
            if (not path_like and found.name == lowered) or suffix in found.extensions + found.read_extensions:
                return found
        return None


def _bare(mime: str) -> str:
    """*mime* lower-cased, without parameters: ``"Text/Plain; charset=utf-8"`` gives ``"text/plain"``."""
    return mime.split(";", 1)[0].strip().lower()


def _load_builtins() -> None:
    from .export import load_formats

    load_formats()


FORMATS: Final = FormatRegistry("format", _load_builtins)
"""Every :class:`Format` by name, ``vs.registry.format``; ``writer(path)`` and ``reader(path)`` pick one by name or extension."""
