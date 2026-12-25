"""
Serialization of element trees to SVG text.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import TYPE_CHECKING, Any

from ..._internal._boxes import measured_box
from ..._internal._color._icc_constants import ICC_PAINTS
from ..._internal._color._sentinels import DeviceTable, active_table, takes_sentinel
from ..._internal._constants import (
    COMPONENT_NS,
    COMPONENT_PREFIX,
    DOCTYPE,
    INKSCAPE_NS,
    STAND_IN_HOOK,
    WRITTEN_TAG,
    XLINK_NS,
)
from ..._internal._escape import escape_attribute, escape_text
from ..._internal._lazy import loaded_instance
from ..._internal._render._perspective import baked_stand_in, needs_baking
from ..._internal._sentinels import MISSING, MissingType
from ...model.attributes.protocols import TextSink
from ...model.attributes.rules import frozen_rules
from ...model.attributes.values import format_value
from ...model.color import Color
from ...model.elements.core import Element
from ...model.pathdata.data import PathData
from ...model.transform.matrix import Matrix
from ._color_profiles import paint_fallback, paint_ink, profile_plan, uses_ink
from ._constants import INK_SUFFIX
from ._inkscape import transform_center
from ._markup import (
    inline_content,
    is_foreign_attribute,
    is_foreign_element,
    open_text,
    ordered,
)
from ._namespaces import document_namespaces
from .options import SerializeOptions

if TYPE_CHECKING:
    from ...types import PathLike

__all__ = ["Writer", "iter_chunks", "to_string", "write"]


class Writer:
    """Turn an element tree into text, honoring :class:`SerializeOptions`.

    Parameters
    ----------
    options : SerializeOptions, optional
        Pre-built options. Defaults to None, in which case `kwargs` build one.
    **kwargs
        Fields of :class:`SerializeOptions`, used when `options` is None.

    See Also
    --------
    to_string : Module-level shortcut.
    write : Module-level shortcut for files and streams.

    Examples
    --------
    >>> from vecscript import Circle
    >>> from vecscript.formats.io import Writer
    >>> Writer(pretty=False, xml_declaration=False).to_string(Circle(5, 5, 2))
    '<circle cx="5" cy="5" r="2"/>'
    """

    def __init__(self, options: SerializeOptions | None = None, **kwargs: Any) -> None:
        self.options = options if options is not None else SerializeOptions(**kwargs)
        self._components: dict[int, list[tuple[str, str]]] = {}
        self._profiles: dict[bytes, str] = {}
        self._lead: list[str] = []
        self._table: DeviceTable | None = None

    def _value(self, name: str, value: Any) -> str:
        if self.options.compact_paths and isinstance(value, PathData):
            return value.svg_value(self.options.precision, compact=True)
        return format_value(value, self.options.precision)

    def _transform(self, element: Element, value: Any) -> str:
        """A matrix written relative to the element's own anchor when that reads better."""
        text = self._value("transform", value)
        if not isinstance(value, Matrix) or not text.startswith("rotate(") or not hasattr(element, "anchor"):
            return text
        return value.svg_value(self.options.precision, anchor=element.anchor,
                               box=measured_box(element.local_bbox))  # type: ignore[attr-defined]

    def _open_tag(self, element: Element, extra: dict[str, str], names: dict[str, str], tag: str,
                  omit: frozenset[str] = frozenset()) -> str:
        attributes = dict(extra)
        for key, value in ordered(element.attributes):
            if key in omit or self.options.plain and is_foreign_attribute(key):
                continue
            if key.startswith("{"):
                namespace, _, local = key[1:].partition("}")
                key = f"{names[namespace]}:{local}"
            elif key in attributes:
                continue
            if self._table is not None and isinstance(value, Color) and value._space.device and not value.shape \
                    and takes_sentinel(element, key):
                attributes[key] = self._table.hex(value)
                continue
            if key not in ICC_PAINTS:
                attributes[key] = self._transform(element, value) if key == "transform" else self._value(key, value)
                continue
            attributes[key] = paint_fallback(value) if isinstance(value, str) else self._value(key, value)
            ink = None if self.options.plain else paint_ink(value, self.options.precision, self._profiles)
            if ink is not None:
                attributes[f"{names[COMPONENT_NS]}:{key}{INK_SUFFIX}"] = ink
        if INKSCAPE_NS in names and not self.options.plain:
            attributes.update({key: self._value(key, value) for key, value in transform_center(element).items()})
        components = self._components.get(id(element))
        if components:
            attributes.update({f"{names[COMPONENT_NS]}:{key}": value for key, value in components})
        parts = [tag] + [f'{k}="{escape_attribute(v)}"' for k, v in attributes.items()]
        return "<" + " ".join(parts)

    def _element(self, element: Element, depth: int, extra: dict[str, str], inline: bool,
                 names: dict[str, str]) -> Iterator[str]:
        opts = self.options
        stand_in = None if opts.plain else getattr(type(element), STAND_IN_HOOK, None)
        parts = stand_in(element) if stand_in is not None else None
        if parts is None and needs_baking(element):
            baked = baked_stand_in(element)
            if baked is not None:
                omit, marks, children = baked
                yield from self._stand_in(element, depth, {**extra, **marks}, inline, names, omit, {}, children)
                return
        if parts is not None:
            yield from self._stand_in(element, depth, extra, inline, names, *parts)
            return
        pad = "" if inline else opts.indent * depth
        namespace = getattr(element, "namespace", None)
        local = getattr(type(element), WRITTEN_TAG, element.tag)
        tag = f"{names[namespace]}:{local}" if namespace in names else local
        yield pad + self._open_tag(element, extra, names, tag)
        batch = loaded_instance(element, "vecscript.model.batch._batch", "Batch")
        items = element.item_markup(opts.precision) if batch else []
        lead, self._lead = (self._lead, []) if depth == 0 else ([], self._lead)
        if not element.children and not items and not lead:
            yield "/>"
            return
        yield ">"
        inner_inline = inline or inline_content(element)
        default = None if namespace in names else namespace
        for markup in lead:
            yield ("" if inner_inline else opts.newline + opts.indent * (depth + 1)) + markup
        for child in element.children:
            if isinstance(child, str):
                yield escape_text(child)
                continue
            if opts.plain and is_foreign_element(child):
                continue
            child_ns = getattr(child, "namespace", None)
            declare = {"xmlns": child_ns} if child_ns and child_ns != default and child_ns not in names else {}
            if not inner_inline:
                yield opts.newline
            yield from self._element(child, depth + 1, declare, inner_inline, names)
        if items:
            between = opts.newline + opts.indent * (depth + 1)
            yield between + between.join(items)
        if not inner_inline:
            yield opts.newline + pad
        yield f"</{tag}>"

    def _stand_in(self, element: Element, depth: int, extra: dict[str, str], inline: bool, names: dict[str, str],
                  omit: frozenset[str], data: dict[str, str], children: list[Element]) -> Iterator[str]:
        """*element* written as a group of *children*, carrying its other attributes and its vecscript *data*."""
        opts = self.options
        pad = "" if inline else opts.indent * depth
        prefix = names.get(COMPONENT_NS)
        marked = {**extra, **({f"{prefix}:{key}": value for key, value in data.items()} if prefix else {})}
        yield pad + self._open_tag(element, marked, names, "g", omit) + ">"
        for child in children:
            child_ns = getattr(child, "namespace", None)
            declare = {"xmlns": child_ns} if child_ns and child_ns not in names else {}
            if not inline:
                yield opts.newline
            yield from self._element(child, depth + 1, declare, inline, names)
        if not inline:
            yield opts.newline + pad
        yield "</g>"

    def iter_chunks(self, element: Element, *, xml_declaration: bool | MissingType = MISSING) -> Iterator[str]:
        """Yield the document in pieces (useful for streaming).

        Joining the chunks gives the same text as :meth:`to_string`.

        Parameters
        ----------
        element : Element
            Root of the tree to write.
        xml_declaration : bool, optional
            Override the ``xml_declaration`` option for this call. Defaults to
            the option's value.

        Yields
        ------
        str
            Consecutive fragments of the document.

        Raises
        ------
        ValueError
            If the options ask for a ``cutter`` file, which only a document writes.

        See Also
        --------
        to_string : Join the chunks into one string.

        Examples
        --------
        >>> from vecscript import Circle
        >>> from vecscript.formats.io import Writer
        >>> list(Writer(pretty=False, xml_declaration=False).iter_chunks(Circle(5, 5, 2)))
        ['<circle cx="5" cy="5" r="2"', '/>']
        """
        opts = self.options
        if opts.cutter is not None:
            raise ValueError("cutter= rebuilds a whole document: write it with doc.to_string(cutter=...) or "
                             "doc.save(path, cutter=...)")
        declaration = opts.xml_declaration if xml_declaration is MISSING else xml_declaration
        if declaration:
            yield f'<?xml version="1.0" encoding="{opts.encoding}" standalone="no"?>{opts.newline or chr(10)}'
        if opts.doctype:
            yield DOCTYPE + (opts.newline or "\n")
        declared, names, self._components = document_namespaces(element, self.options)
        self._table = active_table() if opts.plain else None
        self._profiles, self._lead = ({}, []) if opts.plain else profile_plan(element)
        if self._lead and XLINK_NS not in names:
            declared["xmlns:xlink"] = XLINK_NS
            names[XLINK_NS] = "xlink"
        if not opts.plain and COMPONENT_NS not in names and (uses_ink(element) or any(
                hasattr(type(node), STAND_IN_HOOK) for node in element.iter())):
            declared[f"xmlns:{COMPONENT_PREFIX}"] = COMPONENT_NS
            names[COMPONENT_NS] = COMPONENT_PREFIX
        yield from self._element(element, 0, declared, False, names)
        if opts.newline:
            yield opts.newline

    def to_string(self, element: Element, **kwargs: Any) -> str:
        """Serialize *element* to a string.

        Parameters
        ----------
        element : Element
            Root of the tree to write.
        **kwargs
            Forwarded to :meth:`iter_chunks` (``xml_declaration``).

        Returns
        -------
        str
            The complete document.

        See Also
        --------
        write : Write to a path or stream instead.

        Examples
        --------
        >>> from vecscript import Circle
        >>> from vecscript.formats.io import Writer
        >>> Writer(pretty=False).to_string(Circle(5, 5, 2), xml_declaration=False)
        '<circle cx="5" cy="5" r="2"/>'
        """
        with frozen_rules():
            return "".join(self.iter_chunks(element, **kwargs))

    def write(self, element: Element, target: PathLike | TextSink, **kwargs: Any) -> None:
        """Write to a filesystem path or any object with ``write(str)``.

        Parameters
        ----------
        element : Element
            Root of the tree to write.
        target : str, os.PathLike or TextSink
            Destination path (written with the configured encoding) or text stream.
        **kwargs
            Forwarded to :meth:`iter_chunks` (``xml_declaration``).

        Raises
        ------
        TypeError
            If `target` is neither a path nor a text stream.

        See Also
        --------
        to_string : Return the text instead.

        Examples
        --------
        >>> import io
        >>> from vecscript import Circle
        >>> from vecscript.formats.io import Writer
        >>> stream = io.StringIO()
        >>> Writer(pretty=False, xml_declaration=False).write(Circle(5, 5, 2), stream)
        >>> stream.getvalue()
        '<circle cx="5" cy="5" r="2"/>'
        """
        if isinstance(target, (str, os.PathLike)):
            self._write_path(element, target, **kwargs)
        elif isinstance(target, TextSink):
            self._write_stream(element, target, **kwargs)
        else:
            raise TypeError(f"cannot write to {type(target).__name__}")

    def _write_path(self, element: Element, path: PathLike, **kwargs: Any) -> None:
        with open_text(path, self.options.encoding) as stream:
            self._write_stream(element, stream, **kwargs)

    def _write_stream(self, element: Element, stream: TextSink, **kwargs: Any) -> None:
        with frozen_rules():
            for chunk in self.iter_chunks(element, **kwargs):
                stream.write(chunk)


def iter_chunks(element: Element, **kwargs: Any) -> Iterator[str]:
    """Yield the serialized document in pieces.

    Module-level shortcut for :meth:`Writer.iter_chunks`.

    Parameters
    ----------
    element : Element
        Root of the tree to write.
    **kwargs
        Fields of :class:`SerializeOptions`, plus ``xml_declaration`` to override
        the prolog for this call.

    Yields
    ------
    str
        Consecutive fragments of the document.

    See Also
    --------
    to_string : Join the chunks into one string.

    Examples
    --------
    >>> from vecscript import Circle
    >>> from vecscript.formats.io import iter_chunks
    >>> list(iter_chunks(Circle(5, 5, 2), pretty=False, xml_declaration=False))
    ['<circle cx="5" cy="5" r="2"', '/>']
    """
    xml_declaration = kwargs.pop("xml_declaration", MISSING)
    return Writer(**kwargs).iter_chunks(element, xml_declaration=xml_declaration)


def to_string(element: Element, *, options: SerializeOptions | None = None, **kwargs: Any) -> str:
    """Serialize *element* to a string.

    Builds a :class:`Writer` from the options and returns its output in one piece.

    Parameters
    ----------
    element : Element
        Root of the tree to write.
    options : SerializeOptions, optional
        Pre-built options; otherwise keywords build one. Defaults to None.
    **kwargs
        Fields of :class:`SerializeOptions` (``pretty``, ``precision``...).

    Returns
    -------
    str
        The complete document.

    See Also
    --------
    write : Write to a path or stream.
    iter_chunks : Stream the text in pieces.

    Examples
    --------
    >>> from vecscript import Circle
    >>> to_string(Circle(5, 5, 2), xml_declaration=False, pretty=False)
    '<circle cx="5" cy="5" r="2"/>'
    """
    return Writer(options, **kwargs).to_string(element)


def write(element: Element, target: PathLike | TextSink, **kwargs: Any) -> None:
    """Write *element* to a path or text stream.

    Keywords are the same as in :func:`to_string`.

    Parameters
    ----------
    element : Element
        Root of the tree to write.
    target : str, os.PathLike or TextSink
        Destination path or any object with ``write(str)``.
    **kwargs
        ``options`` or fields of :class:`SerializeOptions`.

    Raises
    ------
    TypeError
        If `target` is neither a path nor a text stream.

    See Also
    --------
    to_string : Return the text instead.
    vecscript.formats.io.write_async : Write to a path in a worker thread.

    Examples
    --------
    >>> import io
    >>> from vecscript import Circle
    >>> from vecscript.formats.io import write
    >>> stream = io.StringIO()
    >>> write(Circle(5, 5, 2), stream, pretty=False, xml_declaration=False)
    >>> stream.getvalue()
    '<circle cx="5" cy="5" r="2"/>'
    """
    options = kwargs.pop("options", None)
    Writer(options, **kwargs).write(element, target)
