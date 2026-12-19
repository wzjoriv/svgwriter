"""
The notebook backend: one ipywidgets input per control beside the drawing, and errors under it.
"""

from __future__ import annotations

import html
from collections.abc import Callable, Mapping
from typing import Any

from ..._internal._constants import MULTI_ROWS
from ..._internal._platform import missing
from ...model.color import parse_color
from .._assets import asset
from ._choices import ColorPicker, Dropdown, MultiSelect, Segmented, SwatchPicker, TextInput, Toggle
from ._constants import (
    CONTROLS_WIDTH,
    ERROR_STYLE,
    GRID_COLUMNS,
    GRID_GAP,
    IMAGE_SHEET,
    IMAGE_STYLE,
    LABEL_WIDTH,
    PANEL_SUMMARY,
    READOUT_WIDTH,
    SWATCH_BLANK,
    SWATCH_CHECK,
    SWATCH_SIZE,
)
from ._control import Control
from ._interact import Changed
from ._numbers import NumberInput, RangeSlider, Slider

_PACKAGE = __name__.rpartition(".")[0]

__all__ = ["NotebookBackend"]

Setter = Callable[[Any], None]


def _widgets() -> Any:
    try:
        import ipywidgets  # type: ignore[import-untyped]
    except ImportError:
        raise missing("ipywidgets", "svg.explore") from None
    return ipywidgets


def _slider(w: Any, control: Slider | RangeSlider, value: Any) -> tuple[Any, Any]:
    whole = isinstance(value[0] if isinstance(value, tuple) else value, int)
    if isinstance(control, RangeSlider):
        kind = w.IntRangeSlider if whole else w.FloatRangeSlider
        widget = kind(value=value, min=control.min, max=control.max, step=control.step, readout=False)
    else:
        kind = w.IntSlider if whole else w.FloatSlider
        widget = kind(value=value, min=control.min, max=control.max, step=control.step, readout=False)
    widget.layout = w.Layout(width="auto", min_width="0", flex="1 1 0")
    readout = w.Label(control.text(value), layout=w.Layout(width=READOUT_WIDTH, flex="none"))
    widget.observe(lambda change: setattr(readout, "value", control.text(change.new)), names="value")
    return widget, w.HBox([widget, readout], layout=w.Layout(flex="1 1 0", min_width="0"))


def _swatches(w: Any, control: SwatchPicker, value: Any, changed: Callable[[int], None]) -> tuple[Any, Setter]:
    buttons = []
    for position, chip in enumerate(control.chips):
        button = w.Button(tooltip=control.labels[position], layout=w.Layout(width=SWATCH_SIZE, height=SWATCH_SIZE, padding="0"))
        button.style.button_color = chip
        button.style.text_color = parse_color(chip).readable().hex
        buttons.append(button)

    def mark(position: int) -> None:
        # Never an empty description: the button view keeps its old text when the new one is empty.
        for index, button in enumerate(buttons):
            button.description = SWATCH_CHECK if index == position else SWATCH_BLANK

    def pick(position: int) -> None:
        mark(position)
        changed(position)

    for position, button in enumerate(buttons):
        button.on_click(lambda _, position=position: pick(position))
    mark(control.index(value))
    return w.HBox(buttons, layout=w.Layout(flex_flow="row wrap")), lambda new: mark(control.index(new))


def _input(w: Any, control: Control, value: Any, send: Callable[[Any], None]) -> tuple[Any, Setter]:
    """The box shown for *control* and a setter that shows a new value; edits call ``send(raw)``."""
    shown_as: Callable[[Any], Any] = _same
    if isinstance(control, SwatchPicker):
        return _swatches(w, control, value, send)
    if isinstance(control, (Slider, RangeSlider)):
        widget, shown = _slider(w, control, value)
    elif isinstance(control, MultiSelect):
        options = [(label, position) for position, label in enumerate(control.labels)]
        widget = shown = w.SelectMultiple(options=options, value=tuple(control.index(item) for item in value),
                                          rows=min(len(options), MULTI_ROWS))
        return shown, _observe(widget, lambda raw: send(list(raw)),
                               lambda new: tuple(control.index(item) for item in new))
    elif isinstance(control, Dropdown):
        options = [(label, position) for position, label in enumerate(control.labels)]
        shown_as = control.index
        if isinstance(control, Segmented) and control.compact:
            widget = shown = w.ToggleButtons(options=options, value=control.index(value),
                                             style={"button_width": "auto"})
        else:
            widget = shown = w.Dropdown(options=options, value=control.index(value))
    elif isinstance(control, Toggle):
        widget = shown = w.Checkbox(value=value, indent=False)
    elif isinstance(control, ColorPicker):
        widget = shown = w.ColorPicker(value=value[:7], concise=False)
        shown_as = _opaque
    elif isinstance(control, NumberInput):
        widget = shown = (w.IntText if isinstance(value, int) else w.FloatText)(
            value=value, **({"step": control.step} if control.step else {}))
    elif isinstance(control, TextInput):
        widget = shown = w.Text(value=value)
    else:
        raise TypeError(f"no notebook input for {type(control).__name__}")
    return shown, _observe(widget, send, shown_as)


def _same(value: Any) -> Any:
    return value


def _opaque(value: str) -> str:
    return value[:7]


def _observe(widget: Any, send: Callable[[Any], None], shown_as: Callable[[Any], Any]) -> Setter:
    """Call ``send`` on the widget's edits; the returned setter shows a value without calling it."""
    quiet = False

    def edited(change: Any) -> None:
        if not quiet:
            send(change.new)

    def show(value: Any) -> None:
        nonlocal quiet
        quiet = True
        try:
            widget.value = shown_as(value)
        finally:
            quiet = False

    widget.observe(edited, names="value")
    return show


class NotebookBackend:
    """The drawing on the left, fit to its space, with the last error under it and the controls on the right.

    As on the preview page; a cell too narrow for both wraps the controls under the drawing. Colors follow
    the notebook's light or dark theme.
    """

    def __init__(self) -> None:
        self._w = _widgets()
        self._image = self._w.HTML()
        self._error = self._w.HTML()
        self._box: Any = None
        self._summary = ""
        self._setters: dict[str, Setter] = {}

    def panel(self, controls: Mapping[str, Control], values: Mapping[str, Any], changed: Changed) -> None:
        """Build one labeled row per control."""
        w = self._w
        rows = []
        for name, control in controls.items():
            shown, self._setters[name] = _input(w, control, values[name], lambda raw, name=name: changed(name, raw))
            title = w.Label(control.label or name, layout=w.Layout(width=LABEL_WIDTH, min_width=LABEL_WIDTH))
            rows.append(w.HBox([title, shown], layout=w.Layout(align_items="center", min_width="0")))
        self._summary = PANEL_SUMMARY.format(names=", ".join(c.label or n for n, c in controls.items()))
        grid = w.GridBox(rows, layout=w.Layout(grid_template_columns=GRID_COLUMNS, grid_gap=GRID_GAP, width="100%"))
        stage = w.VBox([self._image, self._error], layout=w.Layout(flex="1 1 320px", min_width="0"))
        side = w.VBox([grid], layout=w.Layout(flex=f"0 1 {CONTROLS_WIDTH}", min_width="0"))
        self._box = w.HBox([stage, side], layout=w.Layout(width="100%", flex_flow="row wrap", grid_gap=GRID_GAP,
                                                          align_items="flex-start"))

    def sync(self, values: Mapping[str, Any]) -> None:
        """Show *values* on the inputs, for changes made from code; the inputs do not report them back."""
        for name, value in values.items():
            self._setters[name](value)

    def draw(self, svg: str) -> None:
        """Replace the drawing."""
        self._image.value = f'<style>{asset(_PACKAGE, IMAGE_SHEET)}</style><div class="svgwriter-drawing" style="{IMAGE_STYLE}">{svg}</div>'

    def fail(self, message: str | None) -> None:
        """Show or clear the error."""
        self._error.value = f'<pre style="{ERROR_STYLE}">{html.escape(message)}</pre>' if message else ""

    def show(self) -> None:
        """Display the panel in the notebook; outside one there is nothing to show.

        The plain-text form, which saved notebooks show without a kernel, names the controls.
        """
        from IPython import get_ipython  # type: ignore[import-not-found]
        from IPython.display import display  # type: ignore[import-not-found]

        if get_ipython() is not None:
            bundle = self._box._repr_mimebundle_()
            display({**bundle, "text/plain": self._summary}, raw=True)
