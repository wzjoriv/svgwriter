"""
Read SVG text back into the element model using ``xml.etree``.
"""

from __future__ import annotations

import warnings
import xml.etree.ElementTree as ET
from typing import TYPE_CHECKING, Final

from ..._internal._color._icc_constants import ICC_PAINTS
from ..._internal._constants import (
    ASCIIMATH_SOURCE,
    COMPONENT_NS,
    FORMER_NAME,
    FORMER_NAMES,
    KEPT_ATTRIBUTES,
    LATEX_SOURCE,
    MATHML_SOURCE,
    MEDIA_DATA,
    SCOPE_ATTRIBUTES,
    SVG_NS,
    XLINK_NS,
    XML_NS,
)
from ..._internal._enums import Strictness
from ..._internal._follow import settle_read
from ...errors import SvgParseError
from ...model.attributes.names import UNSUPPORTED_ATTRIBUTES
from ...model.elements.core import Category, ContentModel, Element, UnknownElement
from ...model.elements.shapes import Connector, Path
from ...model.elements.structure import Group, Layer, StyleTag
from ._color_profiles import paint_fallback, reopen_colors
from ._component import is_component_uri, restore
from ._constants import CSS_TYPE, INK_SUFFIX, PSEUDO_ATTRIBUTE_RE, STYLESHEET_PI
from ._inkscape import read_transform_centers
from ._markup import split_name
from ._transforms import read_css_transforms

if TYPE_CHECKING:
    from ...types import PathLike

__all__ = ["Strictness", "parse", "parse_file"]

_PREFIXES: Final = {XLINK_NS: "xlink", XML_NS: "xml"}
_IMPLIED: Final = frozenset({SVG_NS, XLINK_NS, XML_NS})


class _Builder(ET.TreeBuilder):
    """A tree builder that also records the namespace prefixes declared in the source."""

    def __init__(self) -> None:
        super().__init__()
        self.prefixes: dict[str, str] = dict(_PREFIXES)
        self.sheets: list[str] = []

    def pi(self, target: str, text: str | None = None) -> None:
        """Keep the ``href`` of each CSS ``<?xml-stylesheet?>``; other processing instructions are dropped."""
        if target != STYLESHEET_PI or not text:
            return
        pseudo = {name: double or single for name, double, single in PSEUDO_ATTRIBUTE_RE.findall(text)}
        if pseudo.get("href") and pseudo.get("type", CSS_TYPE) == CSS_TYPE and pseudo.get("alternate") != "yes":
            self.sheets.append(pseudo["href"])

    def start_ns(self, prefix: str, uri: str) -> None:
        if prefix:
            self.prefixes.setdefault(uri, prefix)




def _complain(message: str, strictness: Strictness) -> None:
    if strictness is Strictness.STRICT:
        raise SvgParseError(message)
    if strictness is Strictness.WARN:
        warnings.warn(message, stacklevel=4)


def _keeps_whitespace(element: Element) -> bool:
    return element.category is Category.TEXT_CONTENT or element.content_model is ContentModel.TEXT


def _add_text(element: Element, text: str | None) -> None:
    if not text or (not text.strip() and not _keeps_whitespace(element)):
        return
    if element.children and isinstance(element.children[-1], str):
        element.children[-1] += text
    else:
        element.children.append(text)


def _ink_of(local: str) -> str:
    paint = local.removesuffix(INK_SUFFIX)
    return paint if paint != local and paint in ICC_PAINTS else ""


def _media(node: ET.Element, attributes: dict[str, str], strictness: Strictness, prefixes: dict[str, str]
           ) -> Element | None:
    """The element a group written for a live video stands in for, or None when *node* is not one."""
    data = {}
    for key, value in node.attrib.items():
        key_ns, key_local = split_name(key)
        if key_ns is not None and is_component_uri(key_ns):
            data[key_local] = value
    poster = next((child for child in node if split_name(child.tag)[1] == "image"), None)
    if MEDIA_DATA not in data or poster is None:
        return None
    from ...motion.video import Video

    own = {prefix for uri, prefix in prefixes.items() if is_component_uri(uri)}
    kept = {key: value for key, value in attributes.items() if key.partition(":")[0] not in own or ":" not in key}
    return Video._reopened(kept, _convert(poster, strictness, prefixes, None).attributes, data)


def _convert(node: ET.Element, strictness: Strictness, prefixes: dict[str, str],
             components: list[tuple[Element, ET.Element]] | None, plain: bool = False) -> Element:
    namespace, local = split_name(node.tag)
    attributes: dict[str, str] = {}
    inks: dict[str, str] = {}
    for key, value in node.attrib.items():
        key_ns, key_local = split_name(key)
        if key_ns is not None and is_component_uri(key_ns) and _ink_of(key_local):
            inks[_ink_of(key_local)] = value
        elif key_ns is not None and is_component_uri(key_ns) and key_local in KEPT_ATTRIBUTES:
            attributes[f"{{{COMPONENT_NS}}}{key_local}"] = value
            if key_local in SCOPE_ATTRIBUTES:
                from ...model.theme.scopes import note_scope

                note_scope()
        elif key_ns is None and key_local in UNSUPPORTED_ATTRIBUTES:
            _complain(f"dropping unsupported scripting attribute {key_local!r} on <{local}>", strictness)
        elif key_ns is None:
            attributes[key_local] = value
        elif key_ns in prefixes:
            attributes[f"{prefixes[key_ns]}:{key_local}"] = value
        else:
            attributes[key] = value
    for paint, ink in inks.items():
        attributes[paint] = f"{paint_fallback(attributes.get(paint, 'black'))} {ink}"
    if "href" in attributes:
        link = attributes.pop("href")
        attributes.setdefault("xlink:href", link)

    if components is not None and not plain and local == "g" and (media := _media(
            node, attributes, strictness, prefixes)) is not None:
        return media
    cls = Element.lookup(local) if namespace in (SVG_NS, None) else None
    element: Element
    if cls is None:
        if namespace in (SVG_NS, None):
            _complain(f"unknown SVG element <{local}>", strictness)
        element = UnknownElement(local, namespace=None if namespace == SVG_NS else namespace)
        element.attributes.update(attributes)
    else:
        if cls is Group and attributes.get("inkscape:groupmode") == "layer":
            cls = Layer
        elif cls is Group and any(key in attributes for key in (LATEX_SOURCE, MATHML_SOURCE, ASCIIMATH_SOURCE)):
            from ...library.math import Equation

            cls = Equation
        elif cls is Path and "inkscape:connector-type" in attributes:
            cls = Connector
        elif cls is Path and attributes.get("sodipodi:type") in ("star", "arc"):
            from ...library.paths import Arc, Star

            cls = Star if attributes["sodipodi:type"] == "star" else Arc
        element = cls.from_attributes(attributes)
    if components is not None and any(
            key.startswith("{") and is_component_uri(key[1:]) and not _ink_of(split_name(key)[1])
            and split_name(key)[1] not in KEPT_ATTRIBUTES for key in node.attrib):
        components.append((element, node))

    _add_text(element, node.text)
    for child_node in node:
        child = _convert(child_node, strictness, prefixes, components, plain)
        child.parent = element
        element.children.append(child)
        _add_text(element, child_node.tail)
    return element


def parse(source: str | bytes, *, strictness: Strictness = Strictness.LENIENT, plain: bool = False) -> Element:
    """Parse SVG text into an element tree.

    Reads the text with ``xml.etree`` and rebuilds it with the library's element
    classes, so the result can be edited and written back out. Attributes in
    other namespaces keep the prefix the source declared (``inkscape:label``),
    and those declarations stay on the root, so writing the tree again uses the
    same prefixes. Inkscape rotation centers (``inkscape:transform-center-x`` and
    ``-y``) become the element's :attr:`~vecscript.model.elements.Transformable.anchor`. Equation groups (``data-latex``, ``data-mathml``,
    ``data-asciimath``) open as :class:`~vecscript.math.Equation`. Inkscape layers open
    as :class:`~vecscript.Layer`, connectors as :class:`~vecscript.Connector`, and stars, polygons and
    ellipses drawn with Inkscape's tools as :class:`~vecscript.paths.Star` and :class:`~vecscript.paths.Arc`.
    Components saved by vecscript come back as their classes when those are loaded (see the Components
    objects guide); anything else opens as the plain SVG it draws, with a
    :class:`~vecscript.errors.ComponentWarning` saying why. A CSS ``<?xml-stylesheet?>`` link becomes a
    first ``<style>`` that imports the same sheet.

    Parameters
    ----------
    source : str or bytes
        The document. A DOCTYPE and XML declaration are accepted.
    strictness : Strictness, optional
        What to do with unknown elements and unsupported attributes. Defaults to
        ``Strictness.LENIENT``.
    plain : bool, optional
        Open components as the plain SVG elements they draw, dropping their ``vecscript:`` data.
        Defaults to False, which rebuilds them.

    Returns
    -------
    Element
        The root, usually an :class:`~vecscript.model.elements.Svg`.

    Raises
    ------
    SvgParseError
        If the text is not well-formed XML, its root is not an SVG element, or,
        when strict, it contains unknown elements or scripting attributes.

    See Also
    --------
    parse_file : Parse from a file path.

    Examples
    --------
    >>> from vecscript.formats.io import parse
    >>> root = parse('<svg xmlns="http://www.w3.org/2000/svg"><circle cx="1" cy="2" r="3"/></svg>')
    >>> type(root).__name__, root.children
    ('Svg', [<Circle circle cx='1' cy='2' r='3'>])
    >>> type(parse('<circle r="2"/>')).__name__
    'Circle'
    """
    builder = _Builder()
    reader = ET.XMLParser(target=builder)
    try:
        reader.feed(_current_names(source))
        root = reader.close()
    except ET.ParseError as exc:
        raise SvgParseError(str(exc)) from exc
    component_prefixes = {prefix for uri, prefix in builder.prefixes.items() if is_component_uri(uri)}
    found: list[tuple[Element, ET.Element]] | None = [] if component_prefixes else None
    element = _convert(root, strictness, builder.prefixes, found, plain)
    if isinstance(element, UnknownElement):
        raise SvgParseError(f"<{element.tag}> is not an SVG element; expected <svg> or an SVG fragment such as <g>")
    declared = {f"xmlns:{prefix}": uri for uri, prefix in builder.prefixes.items()
                if uri not in _IMPLIED and not is_component_uri(uri)}
    element.attributes = {**element.attributes, **declared}
    if builder.sheets:  # a linked style sheet becomes the <style> that imports it, which SVG treats the same
        imports = " ".join(f'@import url("{href}");' for href in builder.sheets)
        element.insert(0, StyleTag(imports))
    read_css_transforms(element)
    read_transform_centers(element)
    reopen_colors(element)
    if found:
        element = restore(element, found, component_prefixes, plain=plain)
    settle_read(element)
    return element


def parse_file(path: PathLike, *, strictness: Strictness = Strictness.LENIENT, plain: bool = False) -> Element:
    """Parse an SVG file.

    Reads the file as bytes, so the encoding declared in the XML prolog is honored.

    Parameters
    ----------
    path : str or os.PathLike
        The file to read.
    strictness : Strictness, optional
        What to do with unknown elements and unsupported attributes. Defaults to
        ``Strictness.LENIENT``.
    plain : bool, optional
        Open components as plain SVG elements (see :func:`parse`). Defaults to False.

    Returns
    -------
    Element
        The root, usually an :class:`~vecscript.model.elements.Svg`.

    Raises
    ------
    SvgParseError
        If the content is malformed or, when strict, unsupported.
    FileNotFoundError
        If `path` does not exist.

    See Also
    --------
    parse : Parse from text instead of a file.

    Examples
    --------
    >>> import tempfile, pathlib
    >>> from vecscript.formats.io import parse_file
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     path = pathlib.Path(folder) / "a.svg"
    ...     _ = path.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
    ...     print(type(parse_file(path)).__name__)
    Svg
    """
    with open(path, "rb") as handle:
        return parse(handle.read(), strictness=strictness, plain=plain)


def _current_names(source: str | bytes) -> str | bytes:
    """*source* with what a file written under the library's former name holds (:data:`FORMER_NAMES`) as written now."""
    if isinstance(source, str):
        if FORMER_NAME in source:
            for old, new in FORMER_NAMES:
                source = source.replace(old, new)
        return source
    if FORMER_NAME.encode() in source:
        for old, new in FORMER_NAMES:
            source = source.replace(old.encode(), new.encode())
    return source


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())

