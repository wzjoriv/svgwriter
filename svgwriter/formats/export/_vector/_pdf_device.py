"""
Ink and profile colours in PDF: the stand-in sRGB colours skia wrote, replaced by device values.

A screen PDF writes ``"cmyk"`` colours as ``DeviceCMYK`` and profile colours in an ``ICCBased`` space holding their
profile; a PDF for a press profile writes them as that press's ink (see :mod:`._pdf_cmyk`).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ...._internal._numbers import format_number
from ._constants import CMYK_PRECISION, EXPONENTIAL, PROCESS_INKS, STITCHING
from ._pdf_objects import Name, Ref, Stream, _decode, _objects

if TYPE_CHECKING:
    from ...._internal._color._icc_output import OutputProfile
    from ...._internal._color._sentinels import DeviceTable
    from ....model.color.color import Color

__all__ = ["device_pdf", "press_shading", "press_values", "remap_function", "shading_colors", "spot_inks"]

_DEVICE_SPACES = {"GRAY": 1, "RGB": 3, "CMYK": 4}


def press_values(color: Color, target: OutputProfile) -> list[float]:
    """*color* as ink of the press profile *target*: its own values when it is already that ink.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from lcms2 import Profile, spaces
    >>> from svgwriter._internal._color._icc_output import output_profile
    >>> from svgwriter.formats.export._vector._pdf_device import press_values
    >>> press = output_profile(Profile.from_space(spaces.cmyk).to_bytes())
    >>> press_values(svg.Color([0, 0.6, 0.9, 0], space="cmyk"), press)
    [0.0, 0.6, 0.9, 0.0]
    """
    from ...._internal._color._transforms import profile_key

    space = color.space
    if space.profile is None or space.key == profile_key(target.profile):
        values = color._channels
    else:
        values = color.to(profile=target.profile)._channels
    return [round(float(v), CMYK_PRECISION) for v in values]


def _icc_size(color: Color) -> int | None:
    profile = color.space.profile
    if profile is None:
        return None
    size = _DEVICE_SPACES.get(str(getattr(profile.color_space, "value", profile.color_space)).upper())
    return size if size == color.space.size else None


class _Spaces:
    """The ``ICCBased`` spaces added to a PDF, one per profile, and their resource names."""

    def __init__(self, first_new: int) -> None:
        self.first_new = first_new
        self.added: list[bytes] = []
        self.refs: dict[bytes, tuple[str, Ref]] = {}
        self.spots: dict[bytes, tuple[str, Ref]] = {}

    def icc(self, color: Color) -> tuple[str, Ref]:
        from ._pdf_rewrite import stream_object

        key = color.space.key
        if key not in self.refs:
            ref = Ref(self.first_new + len(self.added))
            self.added.append(stream_object({"N": color.space.size}, color.space.profile.to_bytes(), compress=True))
            self.refs[key] = (f"SWICC{len(self.refs)}", ref)
        return self.refs[key]


    def spot(self, color: Color, inks: tuple[str, ...]) -> tuple[str, Ref]:
        """A ``Separation`` (one ink) or ``DeviceN`` space naming *color*'s inks, its profile the alternate."""
        from ._pdf_rewrite import serialize, stream_object

        key = color.space.key
        if key not in self.spots:
            alternate = [Name("ICCBased"), self.icc(color)[1]]
            unit = [0, 1] * len(inks)
            tint = Ref(self.first_new + len(self.added))
            self.added.append(stream_object({"FunctionType": 4, "Domain": unit, "Range": unit}, b"{}", compress=False))
            names = [Name(ink) for ink in inks]
            head = [Name("Separation"), names[0]] if len(names) == 1 else [Name("DeviceN"), names]
            self.spots[key] = (f"SWSPOT{len(self.spots)}", Ref(self.first_new + len(self.added)))
            self.added.append(serialize([*head, alternate, tint]))
        return self.spots[key]

    def space(self, color: Color) -> tuple[str, Any] | None:
        """The resource name and colour space *color* is written in, or None for ``DeviceCMYK``/sRGB."""
        inks = spot_inks(color)
        if inks:
            return self.spot(color, inks)
        if _icc_size(color) is None:
            return None
        name, ref = self.icc(color)
        return name, [Name("ICCBased"), ref]


def spot_inks(color: Color) -> tuple[str, ...]:
    """The ink names of *color*'s profile when one of them is a spot ink, else an empty tuple.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._vector._pdf_device import spot_inks
    >>> spot_inks(svg.Color([0, 0, 0, 1], space="cmyk"))
    ()
    """
    from ...._internal._color._icc import colorant_names

    profile = color.space.profile
    if profile is None or _icc_size(color) is None:
        return ()
    inks = colorant_names(profile)
    if len(inks) != color.space.size or all(ink.lower() in PROCESS_INKS for ink in inks):
        return ()
    return tuple(inks)


def _numbers(values: Any) -> bytes:
    return " ".join(format_number(float(v), CMYK_PRECISION) for v in values).encode("ascii")


def _screen_color(color: Color, stroke: bool, spaces: _Spaces, names: dict[str, Any]) -> bytes:
    """The operators that set *color* on a page."""
    if color.space.profile is None:
        return _numbers(color._channels) + (b" K" if stroke else b" k")
    found = spaces.space(color)
    if found is not None:
        name, space = found
        names[name] = space
        return b"/%s %s %s %s" % (name.encode(), b"CS" if stroke else b"cs", _numbers(color._channels),
                                  b"SCN" if stroke else b"scn")
    return _numbers(color.rgb) + (b" RG" if stroke else b" rg")


def shading_colors(objects: dict[int, Any], shading: dict[str, Any], table: DeviceTable,
                   ) -> tuple[list[Color] | None, bool]:
    """The colours a shading's stand-ins name, and whether all its colours are stand-ins of one space."""
    from ._pdf_rewrite import resolved

    values: list[Any] = []

    def collect(function: Any) -> None:
        function = resolved(objects, function)
        if not isinstance(function, dict):
            values.append(None)
        elif function.get("FunctionType") == STITCHING:
            for part in resolved(objects, function.get("Functions", [])):
                collect(part)
        elif function.get("FunctionType") == EXPONENTIAL:
            values.extend([function.get("C0"), function.get("C1")])
        else:
            values.append(None)

    collect(shading.get("Function"))
    if shading.get("Background") is not None:
        values.append(shading["Background"])
    colors = [table.lookup(value) if isinstance(value, list) and len(value) == 3 else None for value in values]
    found = [color for color in colors if color is not None]
    if not found:
        return None, False
    same = len(found) == len(colors) and all(color.space is found[0].space for color in found)
    return found, same


def remap_function(objects: dict[int, Any], function: Any, change: Callable[[list[float]], list[float]]) -> Any:
    """An exponential or stitched function with every ``C0``/``C1`` replaced by ``change(values)``."""
    from ._pdf_rewrite import resolved

    function = resolved(objects, function)
    if not isinstance(function, dict):
        return function
    if function.get("FunctionType") == STITCHING:
        parts = [remap_function(objects, part, change) for part in resolved(objects, function.get("Functions", []))]
        return {**function, "Functions": parts}
    return {**function, **{key: change(function[key]) for key in ("C0", "C1") if key in function}}


def press_shading(objects: dict[int, Any], shading: dict[str, Any], separation: Any) -> dict[str, Any]:
    """A shading whose stand-ins are all one ink space as press ink; other stand-ins back to their sRGB view."""
    table: DeviceTable = separation.device
    found, same = shading_colors(objects, shading, table)
    if found is None:
        return shading

    def change(rgb: list[float]) -> list[float]:
        color = table.lookup(rgb)
        return rgb if color is None else separation.numbers((rgb[0], rgb[1], rgb[2])) if same else [float(v) for v in color.rgb]

    converted = {**shading, "Function": remap_function(objects, shading.get("Function"), change)}
    if isinstance(shading.get("Background"), list):
        converted["Background"] = change(shading["Background"])
    return {**converted, "ColorSpace": Name("DeviceCMYK")} if same else converted


def _screen_shading(objects: dict[int, Any], value: dict[str, Any], table: DeviceTable, spaces: _Spaces,
                    spot_only: bool) -> Any:
    from ._pdf_rewrite import resolved

    shading = resolved(objects, value.get("Shading", value))
    if not isinstance(shading, dict) or not isinstance(shading.get("Function"), (dict, Ref)):
        return None
    found, same = shading_colors(objects, shading, table)
    if found is None:
        return None
    first = found[0]
    if spot_only and not spot_inks(first):
        return None
    found_space = spaces.space(first) if first.space.profile is not None else None
    if same and (first.space.profile is None or found_space is not None):
        space: Any = Name("DeviceCMYK") if found_space is None else found_space[1]

        def change(rgb: list[float]) -> list[float]:
            color = table.lookup(rgb)
            return [float(v) for v in color._channels] if color is not None else rgb
    else:
        space = shading.get("ColorSpace")

        def change(rgb: list[float]) -> list[float]:
            color = table.lookup(rgb)
            return [float(v) for v in color.rgb] if color is not None else rgb
    converted = {**shading, "ColorSpace": space, "Function": remap_function(objects, shading["Function"], change)}
    if isinstance(converted.get("Background"), list):
        converted["Background"] = change(converted["Background"])
    return {**value, "Shading": converted} if "Shading" in value else converted


def device_pdf(data: bytes, table: DeviceTable, *, spot_only: bool = False) -> bytes:
    """Rewrite a skia PDF so the stand-ins of *table* become device colours.

    Spot inks are written in a ``Separation`` or ``DeviceN`` space; with *spot_only* the other stand-ins are left
    for press separation.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(4, 4)
    >>> _ = doc.rect(0, 0, 4, 4, fill=svg.Color([0, 0.6, 0.9, 0], space="cmyk"))
    >>> b"0 0.6 0.9 0 k" in __import__("zlib").decompress(
    ...     (pdf := svg.export.export(doc, "pdf"))[pdf.index(b"stream") + 7:])
    True
    """
    from ._pdf_rewrite import (
        color_edits,
        mask_objects,
        object_spans,
        rebuilt,
        resolved,
        serialize,
        stream_object,
    )

    spans, objects = object_spans(data), _objects(data)
    spaces = _Spaces(max(spans) + 1)
    masks = mask_objects(objects)
    owners: dict[int, int] = {}
    for number, page in objects.items():
        if isinstance(page, dict) and page.get("Type") == "Page":
            contents = resolved(objects, page.get("Contents"))
            for item in contents if isinstance(contents, list) else [page.get("Contents")]:
                if isinstance(item, Ref):
                    owners[item.number] = number
    replaced: dict[int, bytes] = {}
    resources: dict[int, dict[str, Any]] = {}
    for number, value in objects.items():
        if number in masks or number not in spans:
            continue
        info = value.info if isinstance(value, Stream) else value
        if not isinstance(info, dict):
            continue
        own = isinstance(value, Stream) and (info.get("Subtype") == "Form" or info.get("PatternType") == 1)
        if isinstance(value, Stream) and (number in owners or own):
            content = _decode(value)
            names: dict[str, Any] = {}
            parts, last, changed = [], 0, False
            for edit in color_edits(content):
                color = table.lookup(edit.rgb) if edit.rgb is not None else None
                if color is None or spot_only and not spot_inks(color):
                    continue
                parts += [content[last:edit.start], _screen_color(color, edit.suffix[:1].isupper(), spaces, names)]
                last, changed = edit.end, True
            if changed:
                parts.append(content[last:])
                stream_info = dict(value.info)
                if names and own:
                    stream_info["Resources"] = _with_spaces(resolved(objects, stream_info.get("Resources")), names)
                elif names:
                    resources.setdefault(owners[number], {}).update(names)
                replaced[number] = stream_object(stream_info, b"".join(parts), compress=True)
        if info.get("ShadingType") is not None or isinstance(info.get("Shading"), dict):
            if isinstance(value, dict) and (shading := _screen_shading(objects, value, table, spaces, spot_only)) is not None:
                replaced[number] = serialize(shading)
    for page_number, names in resources.items():
        page = objects[page_number]
        held = page.get("Resources")
        if isinstance(held, Ref):
            replaced[held.number] = serialize(_with_spaces(objects.get(held.number), names))
        else:
            replaced[page_number] = serialize({**page, "Resources": _with_spaces(held, names)})
    return rebuilt(data, spans, replaced, spaces.added) if replaced else data


def _with_spaces(resources: Any, names: dict[str, Any]) -> dict[str, Any]:
    resources = dict(resources) if isinstance(resources, dict) else {}
    held = resources.get("ColorSpace")
    resources["ColorSpace"] = {**(held if isinstance(held, dict) else {}),
                               **names}
    return resources
