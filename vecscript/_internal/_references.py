"""
What a reference points at, for comparing references: definitions taken as the one that stands for them.
"""

from __future__ import annotations

from typing import Any

from ._constants import SAME_DEFINITION

__all__ = ["reference_text", "taken_as"]


def reference_text(target: str, element: Any) -> str:
    """The ``#id`` text a reference to *element* (made as *target*) stands for.

    The element's current id, after following what it is taken as (the equal definition a document put in its
    place, or a shared copy's source); *target* when the element is unknown, has no id or the reference is external.
    """
    if element is None or not target.startswith("#"):
        return target
    element = taken_as(element)
    ident = element.attributes.get("id")
    return target if ident is None else f"#{ident}"


def taken_as(element: Any) -> Any:
    """The definition *element* is taken as: itself, the equal one standing in for it, or a shared copy's source."""
    seen = {id(element)}
    while (taken := element.__dict__.get(SAME_DEFINITION)) is not None and id(taken) not in seen:
        seen.add(id(taken))
        element = taken
    return element
