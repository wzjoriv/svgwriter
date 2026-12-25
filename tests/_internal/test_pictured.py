import vecscript as vs
from vecscript._internal._pictured import VIEWERS


def test_show_hook_is_filled_by_tools_show() -> None:
    from vecscript.tools.show import show

    assert VIEWERS["show"] is show


def test_drawable_show_goes_through_the_hook(monkeypatch) -> None:
    calls = []
    monkeypatch.setitem(VIEWERS, "show", lambda item, **options: calls.append((item, options)))
    color = vs.Color("gold")
    color.show(seconds=1.5)
    assert calls == [(color, {"seconds": 1.5, "window": False, "viewer": None})]
