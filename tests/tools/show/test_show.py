from __future__ import annotations

import json
import sys
import threading
import urllib.request

import pytest

import svgwriter as svg
from svgwriter.tools.show import LiveTab, _constants, _show, _tab

REAL_WINDOW = _show._window


def _get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=5) as answer:
        return answer.read().decode("utf-8")


def _post(url: str, values: dict) -> tuple[int, dict]:
    request = urllib.request.Request(url, json.dumps(values).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=5) as answer:
            return answer.status, json.loads(answer.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def _tab_with(opened: list[str], **options) -> LiveTab:
    return LiveTab(port=0, opener=lambda url: opened.append(url) or True, announce=opened.append, reconnect=0,
                   at_exit=False, **options)


class TestPictures:
    def test_viewer_gets_one_document(self) -> None:
        shown = []
        doc = svg.Document(20, 20)
        svg.show(doc, viewer=shown.append)
        assert shown == [doc]

    def test_side_by_side(self) -> None:
        shown = []
        svg.show(svg.circle(0, 0, 5), svg.rect(0, 0, 10, 10), svg.Document(30, 30), viewer=shown.append)
        row = shown[0].root[0]
        assert [child.tag for child in row] == ["svg", "svg", "svg"]
        assert float(row[1].get("x")) > 0

    def test_pictures_sharing_ids_get_unique_ones_whose_references_stay_in_their_picture(self) -> None:
        shown = []
        pictures = [svg.Document.from_string('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
                                             '<circle id="dot" r="2"/><use href="#dot"/></svg>') for _ in range(2)]
        svg.show(*pictures, viewer=shown.append)
        first, second = shown[0].root[0]
        assert [first[0].get("id"), second[0].get("id")] == ["dot", "dot-2"]
        assert [str(first[1].get("xlink:href")), str(second[1].get("xlink:href"))] == ["#dot", "#dot-2"]

    def test_columns_wrap_into_rows(self) -> None:
        shown = []
        svg.show(*(svg.Document(40, 20 + n) for n in range(5)), columns=2, viewer=shown.append)
        places = [(float(p.get("x")), float(p.get("y"))) for p in shown[0].root[0]]
        assert places == [(0, 0), (56, 0), (0, 37), (56, 37), (0, 76)]
        assert shown[0].size == (96.0, 100.0)

    def test_a_long_row_wraps_by_itself(self) -> None:
        shown = []
        svg.show(*(svg.Document(300, 100) for _ in range(5)), viewer=shown.append)
        rows = {float(p.get("y")) for p in shown[0].root[0]}
        assert len(rows) == 2 and float(shown[0].width) <= _constants.ROW_WIDTH

    def test_a_short_row_stays_one_row(self) -> None:
        shown = []
        svg.show(*(svg.circle(0, 0, 5) for _ in range(3)), viewer=shown.append)
        assert {p.get("y") for p in shown[0].root[0]} == {0}

    def test_auto_sized_documents_keep_their_size(self) -> None:
        doc = svg.Document()
        doc.rect(10, 10, 30, 20)
        shown = []
        svg.show(doc, svg.Document(10, 10), viewer=shown.append)
        assert shown[0].size == (56.0, 20.0)

    def test_a_page_sized_in_percent_takes_its_view_box(self) -> None:
        page = svg.Document(width="100%", height="100%", view_box=(0, 0, 50, 30))
        shown = []
        svg.show(page, svg.Document(10, 10), viewer=shown.append)
        assert shown[0].size == (76.0, 30.0)

    def test_columns_below_one_is_refused(self) -> None:
        with pytest.raises(ValueError, match="columns"):
            svg.show(svg.circle(0, 0, 1), svg.circle(0, 0, 2), columns=0, viewer=print)

    def test_every_drawable(self) -> None:
        shown = []
        chart = svg.charts.Bar([1, 3, 2])
        for item in (chart, svg.Color("gold"), svg.circle(0, 0, 4)):
            item.show(viewer=shown.append)
        assert len(shown) == 3 and all(isinstance(page, svg.Document) for page in shown)

    def test_seconds_shows_a_still(self) -> None:
        doc = svg.Document(100, 20)
        ball = doc.circle(10, 10, 5)
        ball.add(svg.Animate(attribute_name="cx", from_=10, to=90, dur=2))
        shown = []
        doc.show(seconds=1, viewer=shown.append)
        assert shown[0][0].get("cx") == "50" and not shown[0].root.find(svg.Animate)

    def test_errors_say_what_to_write(self) -> None:
        with pytest.raises(TypeError, match=r"show\(doc\)"):
            svg.show()
        with pytest.raises(TypeError, match="object"):
            svg.show(object(), viewer=print)

    def test_animate_show_is_still_the_motion(self) -> None:
        dot = svg.circle(0, 0, 4)
        assert dot.animate.appear(at=1) is not None and dot.get("visibility") == "hidden"


class TestRouting:
    def test_notebook_displays_inline(self, monkeypatch) -> None:
        shown = []
        monkeypatch.setattr(svg._internal._platform, "in_notebook", lambda: True)
        monkeypatch.setattr(_show, "_inline", shown.append)
        svg.circle(0, 0, 3).show()
        assert len(shown) == 1

    def test_script_uses_the_tab(self, _no_browser, monkeypatch) -> None:
        monkeypatch.setattr(svg._internal._platform, "has_display", lambda: True)
        svg.show(svg.circle(0, 0, 3))
        svg.show(svg.circle(0, 0, 6))
        assert len(_no_browser) == 1 and len(_tab.tab().server.views) == 2

    def test_window(self, _no_browser) -> None:
        svg.circle(0, 0, 3).show(window=True)
        assert _no_browser == ["window"]

    def test_window_without_tk_says_what_to_install(self, monkeypatch) -> None:
        monkeypatch.setitem(sys.modules, "tkinter", None)
        with pytest.raises(ImportError, match="python3-tk"):
            REAL_WINDOW(svg.Document(5, 5))

    def test_headless_saves_a_file(self, monkeypatch, tmp_path, capsys) -> None:
        monkeypatch.setattr(svg._internal._platform, "has_display", lambda: False)
        monkeypatch.setattr(svg._internal._platform, "temp_dir", lambda: tmp_path)
        svg.show(svg.circle(0, 0, 3))
        saved = list(tmp_path.glob("svgwriter-show-*.svg"))
        assert len(saved) == 1 and str(saved[0]) in capsys.readouterr().out
        assert "<circle" in saved[0].read_text(encoding="utf-8")

    def test_no_browser_prints_the_address(self) -> None:
        said = []
        live = LiveTab(port=0, opener=lambda url: False, announce=said.append, reconnect=0, at_exit=False)
        live.show(svg.Document(5, 5))
        assert said == [f"svgwriter: showing at {live.server.url}"]
        live.close()


class TestLiveTab:
    def test_pushes_reach_the_page(self) -> None:
        opened: list[str] = []
        live = _tab_with(opened)
        live.show(svg.Document(10, 10))
        url = live.server.url
        page = _get(url)
        assert "svgwriter-canvas" in page and "id='svgwriter-build' hidden" in page
        before = int(_get(url + "version"))
        live.show(_doc("teal"))
        assert int(_get(url + "version")) > before
        state = json.loads(_get(url + "state"))
        assert state["follow"] and len(state["views"]) == 2 and "teal" in state["views"][-1]["svg"]
        assert live.server.fetched == state["version"] and opened == [url]
        live.close()

    def test_history_is_capped(self) -> None:
        live = _tab_with([])
        for _ in range(40):
            live.show(svg.Document(5, 5))
        assert len(live.server.views) == 30 and live.server.views[-1]["name"] == "40"
        live.close()

    def test_old_tab_reconnects_instead_of_opening(self) -> None:
        opened: list[str] = []
        live = LiveTab(port=0, opener=lambda url: opened.append(url) or True, reconnect=2, at_exit=False)
        server = live._start()
        threading.Timer(0.1, lambda: _get(server.url + "version")).start()
        live.show(svg.Document(5, 5))
        assert opened == []
        live.close()

    def test_next_port_when_taken(self) -> None:
        first = _tab_with([])
        first.show(svg.Document(5, 5))
        port = first.server.server.server_address[1]
        second = LiveTab(port=port, opener=lambda url: True, reconnect=0, at_exit=False)
        second.show(svg.Document(5, 5))
        assert second.server.server.server_address[1] != port
        first.close()
        second.close()

    def test_exit_waits_for_the_last_fetch(self) -> None:
        live = _tab_with([])
        live.show(svg.Document(5, 5))
        threading.Timer(0.2, lambda: _get(live.server.url + "state")).start()
        live._finish()
        assert live.server.fetched == live.server.version
        live.close()


def _doc(color: str) -> svg.Document:
    doc = svg.Document(10, 10)
    doc.circle(5, 5, 4, fill=color)
    return doc


class TestExploreInTheTab:
    def test_controls_beside_the_picture(self) -> None:
        live = _tab_with([])

        def badge(radius=10, color="#0ea5e9", label="Hi"):
            return svg.circle(radius, radius, radius, fill=color)

        view = svg.explore(badge, radius=(2, 40), backend=live.backend())
        url = live.server.url
        form = json.loads(_get(url + "state"))["views"][-1]["form"]
        assert 'data-name="radius"' in form and "type='color'" in form
        version = int(_get(url + "version"))
        status, answer = _post(url + "values", {"radius": 30})
        assert status == 200 and 'r="30"' in answer["views"][-1]["svg"] and answer["views"][-1]["readouts"]["radius"] == "30"
        assert view.values["radius"] == 30 and int(_get(url + "version")) == version
        assert len(live.server.views) == 1
        assert _post(url + "values", {"nope": 1})[0] == 400
        view.update(radius=12)
        assert int(_get(url + "version")) > version and live.server.panels["1"].values["radius"] == 12
        live.close()

    def test_default_backend_outside_notebooks_is_the_tab(self, _no_browser, monkeypatch) -> None:
        monkeypatch.setattr(svg._internal._platform, "has_display", lambda: True)
        view = svg.explore(lambda size=10: svg.rect(0, 0, size, size))
        assert next(iter(_tab.tab().server.panels.values())).controls.keys() == {"size"} and view.values == {"size": 10}

    def test_show_leaves_the_controls_with_their_picture(self) -> None:
        live = _tab_with([])
        svg.explore(lambda size=10: svg.rect(0, 0, size, size), backend=live.backend())
        live.show(svg.Document(5, 5))
        forms = [view["form"] for view in live.server.state(form=True)["views"]]
        assert list(live.server.panels) == ["1"] and len(forms) == 2 and forms[0] and not forms[1]
        live.close()

    def test_explore_keeps_serving_at_exit_until_interrupted(self, monkeypatch) -> None:
        said: list[str] = []
        live = LiveTab(port=0, opener=lambda url: True, announce=said.append, reconnect=0, at_exit=False)
        svg.explore(lambda size=10: svg.rect(0, 0, size, size), backend=live.backend())

        def interrupt(seconds):
            raise KeyboardInterrupt

        monkeypatch.setattr(_tab, "_interactive", lambda: True)
        monkeypatch.setattr(_tab.time, "sleep", interrupt)
        live._finish()
        assert "Ctrl+C" in said[0]
        live.close()

    @pytest.mark.slow
    def test_explore_without_a_terminal_ends_at_exit(self) -> None:
        said: list[str] = []
        live = LiveTab(port=0, opener=lambda url: True, announce=said.append, reconnect=0, at_exit=False)
        svg.explore(lambda size=10: svg.rect(0, 0, size, size), backend=live.backend())
        live._finish()
        assert not any("Ctrl+C" in line for line in said)
        live.close()


def test_headless_explore_says_so_and_still_works(capsys) -> None:
    view = svg.explore(lambda size=10: svg.rect(0, 0, size, size))
    assert "no display" in capsys.readouterr().out and view.update(size=12).values == {"size": 12}


def test_headless_variable(monkeypatch) -> None:
    monkeypatch.setenv("SVGWRITER_HEADLESS", "1")
    assert not svg._internal._platform.has_display()


class TestEachTabKeepsItsControls:
    def _two(self):
        live = _tab_with([])

        def disc(radius=10):
            return svg.circle(radius, radius, radius)

        def box(side=20, round=False):
            return svg.rect(0, 0, side, side, rx=4 if round else 0)

        first = svg.explore(disc, radius=(2, 40), backend=live.backend())
        second = svg.explore(box, side=(5, 60), backend=live.backend())
        return live, first, second

    def test_every_picture_carries_its_own_form(self) -> None:
        live, _, _ = self._two()
        a, b = json.loads(_get(live.server.url + "state"))["views"]
        assert 'data-name="radius"' in a["form"] and 'data-name="side"' not in a["form"]
        assert 'data-name="side"' in b["form"] and 'data-name="round"' in b["form"]
        assert a["readouts"].keys() == {"radius"} and b["readouts"].keys() == {"side", "round"}
        live.close()

    def test_ids_do_not_repeat_across_tabs(self) -> None:
        live = _tab_with([])
        for _ in range(2):
            svg.explore(lambda radius=10: svg.circle(radius, radius, radius), backend=live.backend())
        a, b = json.loads(_get(live.server.url + "state"))["views"]
        assert "label-v1-radius" in a["form"] and "label-v2-radius" in b["form"]
        live.close()

    def test_an_edit_redraws_its_picture_only(self) -> None:
        live, first, second = self._two()
        url = live.server.url
        before = [view["svg"] for view in live.server.views]
        status, answer = _post(url + "values?view=1", {"radius": 30})
        assert status == 200 and [view["name"] for view in answer["views"]] == ["1"] and answer["partial"]
        assert 'r="30"' in live.server.views[0]["svg"] and live.server.views[1]["svg"] == before[1]
        assert first.values["radius"] == 30 and second.values["side"] == 20
        status, answer = _post(url + "values?view=2", {"side": 33})
        assert status == 200 and 'width="33"' in live.server.views[1]["svg"] and 'r="30"' in live.server.views[0]["svg"]
        live.close()

    def test_an_edit_posted_to_the_wrong_tab_is_refused(self) -> None:
        live, _, _ = self._two()
        assert _post(live.server.url + "values?view=1", {"side": 30})[0] == 400
        assert _post(live.server.url + "values?view=9", {"side": 30})[0] == 400
        live.close()

    def test_code_updates_reach_the_right_tab(self) -> None:
        live, first, second = self._two()
        second.update(side=44)
        a, b = json.loads(_get(live.server.url + "state"))["views"]
        assert b["readouts"]["side"] == "44" and a["readouts"]["radius"] == "10"
        live.close()

    def test_a_failing_tab_shows_its_error_alone(self) -> None:
        live = _tab_with([])

        def broken(n=1):
            if n > 1:
                raise ValueError("too big")
            return svg.circle(0, 0, 3)

        svg.explore(broken, n=(1, 5), backend=live.backend())
        svg.explore(lambda r=3: svg.circle(0, 0, r), backend=live.backend())
        _post(live.server.url + "values?view=1", {"n": 3})
        a, b = json.loads(_get(live.server.url + "state"))["views"]
        assert "too big" in a["error"] and b["error"] == ""
        live.close()

    def test_only_the_newest_panels_stay_live(self) -> None:
        from svgwriter.tools.show._constants import LIVE_PANELS

        live = _tab_with([])
        for _ in range(LIVE_PANELS + 3):
            svg.explore(lambda r=3: svg.circle(0, 0, r), backend=live.backend())
        views = live.server.state(form=True)["views"]
        assert len(live.server.panels) == LIVE_PANELS and len(views) == LIVE_PANELS + 3
        assert not any(view["form"] for view in views[:3]) and all(view["form"] for view in views[3:])
        assert _post(live.server.url + "values?view=1", {"r": 5})[0] == 400
        live.close()

    def test_panels_leave_with_their_pictures(self) -> None:
        live, _, _ = self._two()
        for _ in range(35):
            live.show(svg.Document(5, 5))
        assert live.server.panels == {}
        live.close()
