"""Live controls for drawing functions: notebook panels, preview forms and parameter sweeps.

A control is pure data (:class:`Slider`, :class:`Segmented`, :class:`ColorPicker`, ...), so one declaration
drives a notebook panel (:func:`explore`, the ``widget`` extra), the form of ``vecscript preview`` and an
animation over time (:func:`sweep`). Shorthands stand in for controls: ``(0, 10)`` is a slider,
``["a", "b"]`` a row of buttons, ``True`` a toggle and ``"#ff6347"`` a color picker.

Example
-------
>>> import vecscript as vs
>>> @vs.widgets.controls(radius=(0, 30), color=["tomato", "gold", "teal"])
... def dot(radius=10, color="tomato"):
...     return vs.circle(30, 30, radius, fill=color)
>>> view = vs.explore(dot, backend=vs.widgets.Recorder())  # a panel in a notebook
>>> view.update(radius=25).code()
"dot(radius=25, color='tomato')"
>>> vs.sweep(dot, radius=(5, 30), duration=1).values_at(0.5)
{'color': 'tomato', 'radius': 18}
"""

from __future__ import annotations

from ._choices import (
    ColorPicker,
    Dropdown,
    MultiSelect,
    Segmented,
    SwatchPicker,
    TextInput,
    ThemePicker,
    Toggle,
)
from ._control import Control
from ._infer import control, controls
from ._interact import Backend, Interactive, explore
from ._numbers import NumberInput, RangeSlider, Slider
from ._recorder import Recorder
from ._sweep import Sweep, sweep

__all__ = [
    "Backend",
    "ColorPicker",
    "Control",
    "Dropdown",
    "Interactive",
    "MultiSelect",
    "NumberInput",
    "RangeSlider",
    "Recorder",
    "Segmented",
    "Slider",
    "Sweep",
    "SwatchPicker",
    "TextInput",
    "ThemePicker",
    "Toggle",
    "control",
    "controls",
    "explore",
    "sweep",
]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
