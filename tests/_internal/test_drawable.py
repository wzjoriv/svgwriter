import svgwriter as svg
from svgwriter._internal._drawable import VIEWERS


def test_show_hook_is_filled_by_tools_show() -> None:
    from svgwriter.tools.show import show

    assert VIEWERS["show"] is show


def test_drawable_show_goes_through_the_hook(monkeypatch) -> None:
    calls = []
    monkeypatch.setitem(VIEWERS, "show", lambda item, **options: calls.append((item, options)))
    color = svg.Color("gold")
    color.show(seconds=1.5)
    assert calls == [(color, {"seconds": 1.5, "window": False, "viewer": None})]
