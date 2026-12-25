"""
SMIL animation elements (``animate``, ``set``, ``animateMotion``, ``mpath``, ``animateColor``,
``animateTransform``) and their timing curve, ``Ease``.
"""

from __future__ import annotations

from ._color_transform import AnimateColor, AnimateTransform
from ._easing import Ease
from ._elements import Animate, AnimationElement, Set
from ._keywords import Accumulate, Additive, AnimationFill, CalcMode, Restart, TransformType
from ._motion import AnimateMotion, MPath

__all__ = [
    "Accumulate",
    "Additive",
    "Animate",
    "AnimateColor",
    "AnimateMotion",
    "AnimateTransform",
    "AnimationElement",
    "AnimationFill",
    "CalcMode",
    "Ease",
    "MPath",
    "Restart",
    "Set",
    "TransformType",
]


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
