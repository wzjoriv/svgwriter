"""
Choice attributes: the keyword sets SVG accepts for ``type``, ``mode``, ``edgeMode``, ``fill-rule``, ...

Every choice attribute takes the Python spelling of a keyword (``"fractal_noise"``, ``"source-alpha"``), the
exact SVG one (``"fractalNoise"``) or the enum member (``svg.types.TurbulenceType.FRACTAL_NOISE``), and is written
as the exact SVG keyword.
"""

from __future__ import annotations

import enum
from collections.abc import Iterable
from typing import Any, Final, NamedTuple

__all__ = ["choices", "normalize_choice"]

FILTER_PRIMITIVE = "fe"
ANIMATION_TAGS: Final = frozenset({"animate", "animateColor", "animateMotion", "animateTransform", "set"})
TRANSFER_TAGS: Final = frozenset({"feFuncR", "feFuncG", "feFuncB", "feFuncA"})
CSS_WIDE: Final = frozenset({"inherit", "initial", "unset", "revert"})
"""Keywords every presentation property accepts besides its own."""


class _Choice(NamedTuple):
    """One choice attribute: the keywords it takes on some elements.

    Attributes
    ----------
    key : str
        The SVG attribute name.
    tokens : tuple of str
        The exact SVG keywords.
    tags : frozenset of str or None
        The element tags it applies to; None for every element, ``"fe"`` alone for every filter primitive.
    open : bool
        Other strings are allowed too (``in`` takes result names); only keyword spellings are normalized.
    source : enum type or None
        The enum listing the keywords, if any.
    """

    key: str
    tokens: tuple[str, ...]
    tags: frozenset[str] | None = None
    open: bool = False
    source: type[enum.Enum] | None = None

    def applies(self, tag: str) -> bool:
        """Whether this choice governs the attribute on an element with *tag*."""
        if self.tags is None:
            return True
        return tag in self.tags or (FILTER_PRIMITIVE in self.tags and tag.startswith(FILTER_PRIMITIVE))


def _fold(text: str) -> str:
    return text.replace("-", "").replace("_", "").replace(" ", "").lower()


def _enum(key: str, enum: Any, tags: Iterable[str] | None = None, *, open: bool = False) -> _Choice:  # noqa: A002
    return _Choice(key, tuple(str(member.value) for member in enum), None if tags is None else frozenset(tags),
                  open, enum)


def _words(key: str, words: Any, tags: Iterable[str] | None = None) -> _Choice:
    from typing import get_args

    def flat(value: Any) -> list[str]:
        args: tuple[Any, ...] = value if isinstance(value, tuple) else get_args(value)
        return [str(value)] if not args else [w for arg in args for w in flat(arg)]

    return _Choice(key, tuple(dict.fromkeys(flat(words))), None if tags is None else frozenset(tags))


def _build() -> dict[str, tuple[_Choice, ...]]:
    from ..._internal._typing import CoordinateUnits, FillRule, LengthAdjust, LineCap, LineJoin, SpreadMethod
    from ..elements import (
        Accumulate,
        Additive,
        AnimationFill,
        BlendMode,
        CalcMode,
        Channel,
        ColorMatrixType,
        CompositeOperator,
        EdgeMode,
        MorphologyOperator,
        Restart,
        StandardInput,
        TransferType,
        TransformType,
        TurbulenceType,
        XmlSpace,
    )

    units = ("gradientUnits", "patternUnits", "patternContentUnits", "clipPathUnits", "maskUnits",
             "maskContentUnits", "filterUnits", "primitiveUnits")
    entries = [
        _enum("type", TurbulenceType, {"feTurbulence"}),
        _enum("type", ColorMatrixType, {"feColorMatrix"}),
        _enum("type", TransferType, TRANSFER_TAGS),
        _enum("type", TransformType, {"animateTransform"}),
        _enum("mode", BlendMode, {"feBlend"}),
        _enum("operator", CompositeOperator, {"feComposite"}),
        _enum("operator", MorphologyOperator, {"feMorphology"}),
        _enum("edgeMode", EdgeMode, {"feConvolveMatrix", "feGaussianBlur"}),
        _enum("xChannelSelector", Channel, {"feDisplacementMap"}),
        _enum("yChannelSelector", Channel, {"feDisplacementMap"}),
        _enum("in", StandardInput, {FILTER_PRIMITIVE}, open=True),
        _enum("in2", StandardInput, {FILTER_PRIMITIVE}, open=True),
        _enum("restart", Restart, ANIMATION_TAGS),
        _enum("fill", AnimationFill, ANIMATION_TAGS),
        _enum("calcMode", CalcMode, ANIMATION_TAGS),
        _enum("additive", Additive, ANIMATION_TAGS),
        _enum("accumulate", Accumulate, ANIMATION_TAGS),
        _enum("xml:space", XmlSpace),
        _words("fill-rule", FillRule),
        _words("clip-rule", FillRule),
        _words("stroke-linecap", LineCap),
        _words("stroke-linejoin", LineJoin),
        _words("spreadMethod", SpreadMethod),
        _words("lengthAdjust", LengthAdjust),
        _words("color-interpolation", ("auto", "sRGB", "linearRGB", "inherit")),
        _words("color-interpolation-filters", ("auto", "sRGB", "linearRGB", "inherit")),
        _words("text-anchor", ("start", "middle", "end", "inherit")),
        *(_words(key, CoordinateUnits) for key in units),
    ]
    table: dict[str, list[_Choice]] = {}
    for entry in entries:
        table.setdefault(entry.key, []).append(entry)
    return {key: tuple(found) for key, found in table.items()}


_TABLE: dict[str, tuple[_Choice, ...]] = {}


def choices() -> dict[str, tuple[_Choice, ...]]:
    """Every choice attribute by SVG name.

    Returns
    -------
    dict of str to tuple of _Choice
        The choices for each attribute name (one per group of elements it applies to).

    Examples
    --------
    >>> from svgwriter.model.attributes.choices import choices
    >>> [c.tokens for c in choices()["type"] if "feTurbulence" in (c.tags or ())]
    [('fractalNoise', 'turbulence')]
    """
    if not _TABLE:
        _TABLE.update(_build())
    return _TABLE


def normalize_choice(tag: str, key: str, value: str) -> str:
    """The exact SVG keyword *value* spells for attribute *key* on a *tag* element.

    Case, ``-``, ``_`` and spaces are ignored when matching, so ``"fractal_noise"``, ``"fractal-noise"`` and
    ``"fractalNoise"`` all give ``"fractalNoise"``. Attributes that are not choices return *value* unchanged.

    Parameters
    ----------
    tag : str
        The element's tag.
    key : str
        The SVG attribute name.
    value : str
        The value as given.

    Returns
    -------
    str
        The SVG keyword; *value* itself when it already is one or the attribute is not a choice.

    Raises
    ------
    ValueError
        If *value* is none of the attribute's keywords; the message lists them.

    Examples
    --------
    >>> from svgwriter.model.attributes.choices import normalize_choice
    >>> normalize_choice("feTurbulence", "type", "fractal_noise")
    'fractalNoise'
    >>> normalize_choice("feOffset", "in", "source_alpha"), normalize_choice("feOffset", "in", "shadow")
    ('SourceAlpha', 'shadow')
    >>> normalize_choice("feMorphology", "operator", "melt")
    Traceback (most recent call last):
    ...
    ValueError: 'melt' is not a valid operator for <feMorphology>; choose one of 'erode', 'dilate'

    """
    for choice in choices().get(key, ()):
        if not choice.applies(tag):
            continue
        if value in choice.tokens:
            return value
        folded = _fold(value)
        for token in choice.tokens:
            if _fold(token) == folded:
                return token
        if choice.source is not None:
            for member in choice.source:
                if _fold(member.name) == folded:
                    return str(member.value)
        if choice.open or (choice.tags is None and folded in CSS_WIDE):
            return value
        listed = ", ".join(map(repr, choice.tokens))
        raise ValueError(f"{value!r} is not a valid {key} for <{tag}>; choose one of {listed}")
    return value


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
