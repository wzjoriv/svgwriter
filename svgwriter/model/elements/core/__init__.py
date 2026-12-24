"""
The ``Element`` base, its registry and machinery, typed containers and the fallback element.
"""

from __future__ import annotations

from ._access import follow_strokes
from ._container import Container, GraphicsContainer
from ._element import AttrValue, Category, ContentModel, Element
from ._factory import ElementFactory
from ._tree import (
    adopt_definitions,
    define_references,
    foreign_definition,
    references_of,
    refresh_from,
    refresh_shared,
    rename_ids,
    share_definition,
)
from ._unknown import UnknownElement

__all__ = [
    "AttrValue",
    "Category",
    "Container",
    "ContentModel",
    "Element",
    "ElementFactory",
    "GraphicsContainer",
    "UnknownElement",
    "adopt_definitions",
    "follow_strokes",
    "foreign_definition",
    "references_of",
    "refresh_shared",
    "refresh_from",
    "define_references",
    "rename_ids",
    "share_definition",
]


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
