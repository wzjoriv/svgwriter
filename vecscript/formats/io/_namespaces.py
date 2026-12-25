"""
The namespace declarations and prefixes a written document uses.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._constants import (
    COMPONENT_NS,
    COMPONENT_PREFIX,
    KNOWN_NAMESPACES,
    SHEET_THEME_KEY,
    SVG_NS,
)
from ...model.elements.core import Element, UnknownElement
from ._component import save_data
from ._constants import FOREIGN_PREFIX, NAMESPACE_DECLARATION
from ._markup import is_foreign_attribute, used_namespaces

if TYPE_CHECKING:
    from .options import SerializeOptions

__all__ = ["document_namespaces"]


def document_namespaces(element: Element, options: SerializeOptions
                        ) -> tuple[dict[str, str], dict[str, str], dict[int, list[tuple[str, str]]]]:
    """The declarations written on the top element, each namespace URI's prefix, and the saved data of
    each component by element id.

    A file with component data also names the theme that wrote its theme sheet, on the sheet; without a sheet
    it names the document's theme on the root, so opening rebuilds the components in it.
    """
    declared: dict[str, str] = {}
    if element.tag == "svg" and not isinstance(element, UnknownElement):
        declared.update(options.namespaces)
    found: list[Element] | None = None if options.plain or not options.reopen else []
    prefixes, attribute_uris, element_uris = used_namespaces(element, found)
    components = save_data(found, options.precision) if found else {}
    if components:
        declared.setdefault(f"xmlns:{COMPONENT_PREFIX}", COMPONENT_NS)
        sheet = next((child for child in element.children if isinstance(child, Element)
                      and SHEET_THEME_KEY in child.__dict__), None)
        if sheet is not None:
            components[id(sheet)] = [("sheet-theme", sheet.__dict__[SHEET_THEME_KEY])]
        elif element.tag == "svg":
            from ...model.theme.sheet import file_theme_name

            named = file_theme_name(element)
            if named is not None:
                components.setdefault(id(element), []).append(("document-theme", named))
    scope: Element | None = element
    while scope is not None:
        for key, value in scope.attributes.items():
            if key.startswith(NAMESPACE_DECLARATION + ":") and (
                    scope is element or key.partition(":")[2] in prefixes
                    or value in attribute_uris or value in element_uris):
                declared.setdefault(key, str(value))
        scope = scope.parent
    if "xlink" not in prefixes:
        declared.pop("xmlns:xlink", None)
    for prefix in sorted(prefixes):
        if prefix in KNOWN_NAMESPACES:
            declared.setdefault(f"xmlns:{prefix}", KNOWN_NAMESPACES[prefix])
    names = {uri: key.partition(":")[2] for key, uri in declared.items() if ":" in key}
    known = {uri: prefix for prefix, uri in KNOWN_NAMESPACES.items()} | {COMPONENT_NS: COMPONENT_PREFIX}
    for uri in sorted(attribute_uris | element_uris):
        if uri in names or uri == SVG_NS:
            continue
        if uri in known:
            prefix = known[uri]
        elif uri in attribute_uris:
            prefix = next(f"{FOREIGN_PREFIX}{n}" for n in range(len(declared) + 1)
                          if f"xmlns:{FOREIGN_PREFIX}{n}" not in declared)
        else:
            continue
        declared[f"xmlns:{prefix}"] = uri
        names[uri] = prefix
    if options.plain:
        declared = {key: uri for key, uri in declared.items() if not is_foreign_attribute(key)}
        names = {uri: prefix for uri, prefix in names.items() if f"xmlns:{prefix}" in declared}
    return declared, names, components
