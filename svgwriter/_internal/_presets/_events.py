"""Event presets: the events an animation can start on (``element.animate.on``)."""

from __future__ import annotations

from dataclasses import dataclass

from .._registry import Registry


@dataclass(frozen=True)
class Event:
    """An event that starts animations: ``el.animate.on(name)``, registered in ``svg.registry.event``.

    Parameters
    ----------
    name : str
        The name ``el.animate.on`` takes (``"click"``, ``"longpress"``).
    svg_event : str, optional
        The SVG 1.1 event it starts on in SVG and HTML, the token of a SMIL ``begin`` (``"mousedown"``).
        Defaults to None: SVG can't express the event, so SVG and HTML keep the resting state and say so in
        the export's loss warning, while a format of your own can still read the name from the model.
    back_event : str, optional
        The SVG 1.1 event that plays the animations back to where they started (``"mouseout"`` for
        ``"hover"``). Defaults to None: the animations play once and stay.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.registry.event.get("hover")
    Event(name='hover', svg_event='mouseover', back_event='mouseout')
    >>> svg.registry.event.get("enter")
    Event(name='enter', svg_event='mouseover', back_event=None)
    """

    name: str
    svg_event: str | None = None
    back_event: str | None = None


class EventPresets(Registry[Event]):
    """Events that start animations, by name: ``el.animate.on(name)`` takes any registered one.

    The built-in ones are ``click``, ``hover`` (plays back when the pointer leaves), ``enter`` (plays once
    when the pointer arrives), ``leave``, ``press``, ``release``, ``focus``, ``blur`` and ``double_click``,
    the SVG 1.1 event names as written (``mousemove``, ``activate``, ``load``, ...), and the DOM events
    ``dblclick``, ``mouseenter`` and ``mouseleave``, which browsers start SMIL on too (``mouseenter`` and
    ``mouseleave`` ignore the pointer moving between the children of a group). Register one with
    a call, ``svg.registry.event(name, svg_event=None, replace=False)``, where *svg_event* is the SVG 1.1 event it
    starts on in SVG and HTML (the SMIL ``begin`` token). Each format maps the events it supports: SVG and
    HTML write the token, PowerPoint turns events starting on ``click``, ``mousedown`` or ``mouseup`` into
    click triggers; an event a format can't express leaves the animation at rest and joins the export's
    single loss warning. The animation's ``begin`` keeps the event name (``begin.event``), so a format of
    your own can map it. Packages add events through the ``svgwriter.event`` entry-point group, whose object
    is an :class:`~svgwriter.types.Event`.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.registry.event("longpress", svg_event="mousedown")
    Event(name='longpress', svg_event='mousedown', back_event=None)
    >>> key = svg.Document(20, 20).rect(0, 0, 20, 20, id="key")
    >>> _ = key.animate.on("longpress").pulse(0.5)
    >>> begin = key.children[-1].get("begin")
    >>> str(begin), begin.event
    ('key.mousedown', 'longpress')
    >>> key.animate.on("longpres")  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ...
    svgwriter.errors.UnknownNameError: unknown event 'longpres'; did you mean 'longpress' or 'press'? ...
    >>> _ = svg.registry.event.unregister("longpress")
    """

    def __call__(self, name: str, *, svg_event: str | None = None, back_event: str | None = None,  # type: ignore[override]
                 replace: bool = False) -> Event:
        """Register the event *name*, started by the SVG 1.1 event *svg_event*, and return it.

        Parameters
        ----------
        name : str
            The name ``el.animate.on`` takes.
        svg_event : str, optional
            The SVG 1.1 event (SMIL ``begin`` token) it starts on in SVG and HTML. Defaults to None, for
            events SVG can't express.
        back_event : str, optional
            The SVG 1.1 event that plays the animations back (``"mouseout"``). Defaults to None.
        replace : bool, optional
            Replace an event registered under the name, a built-in one included. Defaults to False.

        Returns
        -------
        Event
            The registered event.

        Raises
        ------
        ValueError
            If the name is taken and *replace* is False, or a name is not a single word.
        """
        return self.register(Event(name, svg_event, back_event), replace=replace)

    def _prepare(self, name: str, item: Event) -> Event:
        if not isinstance(item, Event):
            raise TypeError(f"event {name!r} must be an svg.types.Event; register one with "
                            f"svg.registry.event({name!r}, svg_event='mousedown')")
        if not name or any(character.isspace() or character in ".+;" for character in name):
            raise ValueError(f"event names are single words without '.', '+' or ';', not {name!r}")
        if item.svg_event is not None and not item.svg_event.isidentifier():
            raise ValueError(f"event {name!r}: svg_event= takes an SVG event name such as 'mousedown', not {item.svg_event!r}")
        if item.back_event is not None and not item.back_event.isidentifier():
            raise ValueError(f"event {name!r}: back_event= takes an SVG event name such as 'mouseout', not {item.back_event!r}")
        return item if item.name == name else Event(name, item.svg_event, item.back_event)
