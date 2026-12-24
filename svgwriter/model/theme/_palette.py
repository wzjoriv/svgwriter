"""
Palette sources with groups: flattening nested groups to dotted names and merging changes into them.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from ._constants import PALETTE_BASE

__all__ = ["dotted_tables", "flat_palette", "merged_sources"]


def flat_palette(sources: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    """Palette *sources* with groups (nested mappings) as dotted names: ``{"tiger": {"shade": c}}`` gives
    ``tiger.shade``. Other values, None included, are kept as they are.

    Examples
    --------
    >>> from svgwriter.model.theme._palette import flat_palette
    >>> flat_palette({"ink": "black", "tiger": {"base": "orange", "eye": {"base": "navy"}}})
    {'ink': 'black', 'tiger.base': 'orange', 'tiger.eye.base': 'navy'}
    """
    from .palette import Palette

    flat: dict[str, Any] = {}
    for name, source in sources.items():
        if isinstance(source, Mapping) and not isinstance(source, Palette):
            flat.update(flat_palette(source, f"{prefix}{name}."))
        else:
            flat[f"{prefix}{name}"] = source
    return flat


def dotted_tables(names: Iterable[str]) -> frozenset[str]:
    """Every table (or group) the dotted *names* make: ``a.b.c`` makes ``a`` and ``a.b``.

    Examples
    --------
    >>> from svgwriter.model.theme._palette import dotted_tables
    >>> sorted(dotted_tables(["ink", "tiger.base", "tiger.eye.base"]))
    ['tiger', 'tiger.eye']
    """
    parts = (name.split(".") for name in names)
    return frozenset(".".join(split[:end]) for split in parts for end in range(1, len(split)))


def merged_sources(current: Mapping[str, Any], changes: Mapping[str, Any],
                   inherited: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """*current* palette sources with *changes* (dotted names or nested groups) merged in, key by key.

    A color given for a group's name sets the group's ``base``; a group given over a color makes the color its
    ``base``. None takes back the *inherited* source of that name, else drops it; on a group's name it does so
    for the whole group.

    Examples
    --------
    >>> from svgwriter.model.theme._palette import merged_sources
    >>> merged_sources({"tiger": "orange"}, {"tiger": {"shade": "brown"}})
    {'tiger.base': 'orange', 'tiger.shade': 'brown'}
    >>> merged_sources({"tiger.base": "orange", "tiger.shade": "brown"}, {"tiger": "red"})
    {'tiger.base': 'red', 'tiger.shade': 'brown'}
    >>> merged_sources({"a": "red", "b": "blue"}, {"b": None}, {"b": "navy"})
    {'a': 'red', 'b': 'navy'}
    """
    merged = dict(current)
    kept = inherited or {}
    for name, source in flat_palette(changes).items():
        if source is None:
            for key in dict.fromkeys(key for key in (*merged, *kept) if key == name or key.startswith(f"{name}.")):
                if key in kept:
                    merged[key] = kept[key]
                else:
                    merged.pop(key, None)
            continue
        if name not in merged and any(key.startswith(f"{name}.") for key in merged):
            name = f"{name}.{PALETTE_BASE}"
        parts = name.split(".")
        for end in range(1, len(parts)):
            head = ".".join(parts[:end])
            if head in merged:
                merged.setdefault(f"{head}.{PALETTE_BASE}", merged.pop(head))
        merged[name] = source
    return merged
