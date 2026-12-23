"""Interface components: saving and reopening, redrawing on set, parts, themes, choices and their inputs."""

from __future__ import annotations

import warnings

import pytest

import svgwriter as svg
from svgwriter.library.ui._constants import TONES
from svgwriter.library.ui._labels import key_names

THEMES = [(name, scheme) for name in ("default", "paper", "print", "mono", "brutalist", "dracula", "one", "sketch")
          for scheme in ("light", "dark")]
AA_TEXT = 4.5


def box(element: svg.Element) -> svg.BBox:
    found = element.bbox
    assert found is not None
    return found


def made() -> list[svg.Element]:
    """One of each component, with options away from their defaults."""
    return [
        svg.ui.Badge("Beta", tone="info", variant="outline", icon="ui.star"),
        svg.ui.Button("Save", tone="success", variant="soft", icon="ui.check", width=120, corner_radius=20),
        svg.ui.Kbd(["Ctrl", "K"]),
        svg.ui.Avatar("Ada Lovelace", size=48, status="busy", corner_radius=8),
        svg.ui.ProgressBar(0.3, width=120, height=6, tone="warning", text="{:.0%} done"),
        svg.ui.ProgressRing(0.66, size=60, thickness=6, text="2/3"),
        svg.ui.Rating(2.5, out_of=4, size=12),
        svg.ui.Toggle("Wi-Fi", checked=True, tone="success"),
        svg.ui.Checkbox("All", checked=None),
        svg.ui.Radio("Yearly", checked=True),
        svg.ui.Slider(0.8, width=90, tone="error"),
        svg.ui.Table([["Ada", 1815], ["Grace", 1906]], header=["Name", "Born"], zebra=False, format="d"),
        svg.ui.KeyValueList([("Plan", "Team"), ("Seats", 12)], dividers=True),
        svg.ui.Stat("$4.2k", title="Revenue", change="-3%", note="vs May", good="down"),
        svg.ui.Timeline({"Q1": "Plan", "Q2": "Build"}, direction="horizontal", current=0, spacing=90),
        svg.ui.Tabs(["One", "Two"], selected=-1, variant="pills", tone="info"),
        svg.ui.Breadcrumbs(["Home", "Docs"], separator="/"),
        svg.ui.Steps(["Cart", "Pay", "Done"], current=1, spacing=80),
        svg.ui.Alert("All good.", title="Saved", tone="success", icon="ui.heart", width=260),
        svg.ui.ChatBubble("On my way!", side="end", tone="info", variant="outline", time="9:41", width=240),
        svg.ui.ChatBubble(svg.circle(0, 0, 30, fill="gold"), variant="ghost", tail=False),
        svg.ui.Divider("or", width=200, text_align="end"),
        svg.ui.Card("Body text", svg.ui.Badge("New"), title="Inbox", subtitle="Today", width=220, padding=12),
    ]


def reopened(*elements: svg.Element) -> list[svg.Element]:
    doc = svg.Document(2000, 2000)
    for element in elements:
        doc.add(element)
    text = doc.to_string()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return [node for node in svg.Document.from_string(text).root if node.tag not in ("style", "defs")]


def test_every_component_is_listed_in_the_ui_category_with_a_tag() -> None:
    names = svg.ui.list()
    assert len(names) == 22 and all(name.startswith("ui.") for name in names)
    assert svg.ui.list("control") == ["ui.button", "ui.checkbox", "ui.radio", "ui.slider", "ui.toggle"]
    assert svg.components.get("ui.table") is svg.ui.Table and svg.components.ui.Card is svg.ui.Card
    assert all(svg.registry.component.tags_of(name) for name in names)


def test_every_component_reopens_as_itself_with_its_parameters() -> None:
    elements = made()
    again = reopened(*elements)
    assert [type(item) for item in again] == [type(item) for item in elements]
    for before, after in zip(elements, again, strict=True):
        params, wanted = after.to_params(), before.to_params()
        assert [type(child) for child in params.pop("children", [])] == [type(child) for child in wanted.pop("children", [])]
        if isinstance(wanted.get("content"), svg.Element):
            shown, given = params.pop("content"), wanted.pop("content")
            assert (type(shown), shown.bbox, shown.get("fill")) == (type(given), given.bbox, given.get("fill"))
        assert params == wanted, type(before).__name__
        assert [t.text_content for t in after.find_all("text")] == [t.text_content for t in before.find_all("text")]


def test_the_card_reopens_with_its_title_once() -> None:
    card = svg.ui.Card("Body", title="Inbox", padding=0)
    (again,) = reopened(card)
    assert isinstance(again, svg.ui.Card) and again.title == "Inbox" and again.padding == 0
    assert [t.text_content for t in again.find_all("text")].count("Inbox") == 1
    assert len(again.slots) == 2


def test_part_edits_survive_a_redraw_and_a_save() -> None:
    toggle = svg.ui.Toggle("Dark mode")
    toggle.parts.knob.opacity = 0.5
    toggle.checked = True
    assert toggle.parts.knob.opacity == 0.5
    (again,) = reopened(toggle)
    assert again.checked is True and again.parts.knob.opacity == 0.5


def test_setting_a_parameter_draws_again() -> None:
    bar = svg.ui.ProgressBar(0.2, width=100)
    bar.value = 0.9
    assert bar.parts.bar.get("width") == pytest.approx(90)
    bar.value = 7
    assert bar.parts.bar.get("width") == pytest.approx(100)
    badge = svg.ui.Badge("Old")
    badge.text, badge.tone = "New", "success"
    assert badge.parts.text.text_content == "New" and "role-ui-success-soft" in badge.parts.plate.classes
    steps = svg.ui.Steps(["a", "b", "c"])
    steps.current = 2
    assert [name.classes for name in steps.parts.names] == [["role-ui-text"]] * 3
    tabs = svg.ui.Tabs(["a", "b"])
    tabs.selected = 1
    assert tabs.parts.titles[1].get("font-weight") == "bold"


def test_font_size_scales_a_component() -> None:
    small, large = svg.ui.Button("Go"), svg.ui.Button("Go", font_size=28)
    assert box(large).height == pytest.approx(box(small).height * 2)
    assert float(large.parts.text.get("font-size")) == 28


def test_values_are_clamped_and_animate() -> None:
    assert svg.ui.ProgressRing(-1).parts.text.text_content == "0%"
    assert len(svg.ui.Rating(9).parts.filled) == 5
    doc = svg.Document(200, 40)
    bar = doc.add(svg.ui.ProgressBar(0.0))
    bar.animate.value(1.0, 1)
    assert "<animate" in doc.to_string()


@pytest.mark.parametrize(("name", "scheme"), THEMES)
def test_every_theme_draws_them_with_its_roles(name: str, scheme: str) -> None:
    doc = svg.Document(2000, 2000, theme=name, color_scheme=scheme)
    for element in made():
        doc.add(element)
    css = doc.to_string()
    for role in ("ui-text", "ui-track", "ui-success-soft", "ui-info-edge", "ui-key-edge", "ui-star"):
        assert f".role-{role}" in css, role


@pytest.mark.parametrize(("name", "scheme"), THEMES)
def test_tone_text_reads_on_the_page_and_on_its_tint(name: str, scheme: str) -> None:
    theme = getattr(svg.themes.get(name), scheme)
    grounds = (theme.palette.background, theme.palette.surface)
    for tone in TONES:
        ink = svg.Color(theme.style(f"ui.{tone}.ink")["fill"])
        for ground in (*grounds, svg.Color(theme.style(f"ui.{tone}.soft")["fill"])):
            assert ink.contrast(ground) >= AA_TEXT, (tone, ground.hex)
        on = svg.Color(theme.style(f"ui.{tone}.on")["fill"])
        assert on.contrast(svg.Color(theme.style(f"ui.{tone}")["fill"])) >= AA_TEXT, tone


def test_a_dark_component_on_a_light_page_takes_the_dark_side() -> None:
    doc = svg.Document(200, 60, theme="default", color_scheme="light")
    doc.add(svg.ui.Button("Dark", color_scheme="dark"))
    css = doc.to_string()
    dark = svg.Color(svg.themes.get("default").dark.style("ui.primary")["fill"]).hex
    assert dark in css.lower()


@pytest.mark.parametrize(("make", "message"), [
    (lambda: svg.ui.Badge("x", tone="pink"), "unknown badge tone 'pink'"),  # pyright: ignore[reportArgumentType]
    (lambda: svg.ui.Button("x", variant="flat"), "unknown button variant 'flat'"),  # pyright: ignore[reportArgumentType]
    (lambda: svg.ui.Badge("x", variant="ghost"), "unknown badge variant 'ghost'"),  # pyright: ignore[reportArgumentType]
    (lambda: svg.ui.Avatar("x", status="asleep"), "unknown avatar status"),  # pyright: ignore[reportArgumentType]
    (lambda: svg.ui.Tabs(["a"], selected=3), "out of range"),
    (lambda: svg.ui.Tabs([]), "no tabs"),
    (lambda: svg.ui.Steps(["a"], current=4), "out of range"),
    (lambda: svg.ui.Kbd([]), "no keys"),
    (lambda: svg.ui.Table([[1, 2]], text_align=["start"]), "2 columns"),
    (lambda: svg.ui.Timeline([("a",)]), "a timeline event"),  # pyright: ignore[reportArgumentType]
    (lambda: svg.ui.Divider("x", text_align="left"), "unknown divider text_align"),  # pyright: ignore[reportArgumentType]
    (lambda: svg.ui.Alert("x", width=20), "no room"),
    (lambda: svg.ui.ChatBubble("x", side="left"), "unknown chat_bubble side 'left'"),  # pyright: ignore[reportArgumentType]
    (lambda: svg.ui.ChatBubble("x", width=20), "no room"),
    (lambda: svg.ui.ProgressRing(0.5, thickness=40), "thickness"),
])
def test_bad_choices_name_the_good_ones(make, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        make()


def test_values_that_are_not_numbers_raise_type_errors() -> None:
    with pytest.raises(TypeError, match="number from 0 to 1"):
        svg.ui.ProgressBar("full")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="number of stars"):
        svg.ui.Rating("five")  # type: ignore[arg-type]


@pytest.mark.parametrize(("keys", "names"), [
    ("Esc", ["Esc"]), ("+", ["+"]), ("Ctrl+Shift+P", ["Ctrl", "Shift", "P"]), ("Ctrl++", ["Ctrl", "+"]),
    (["⌘", "K"], ["⌘", "K"])])
def test_shortcuts_split_into_keys(keys, names: list[str]) -> None:
    assert key_names(keys) == names


class _Frame:
    """Enough of a data frame for a table: its columns and its rows as tuples."""

    columns = ("City", "Rain")

    def itertuples(self, index: bool = True):
        return iter([("Oslo", 763), ("Lima", 6)])


@pytest.mark.parametrize("rows", [
    [{"City": "Oslo", "Rain": 763}, {"City": "Lima", "Rain": 6}],
    {"City": ["Oslo", "Lima"], "Rain": [763, 6]},
    _Frame(),
])
def test_tables_take_rows_mappings_columns_and_frames(rows) -> None:
    table = svg.ui.Table(rows)
    assert [cell.text_content for cell in table.parts.header] == ["City", "Rain"]
    assert [[cell.text_content for cell in row] for row in table.parts.cells] == [["Oslo", "763"], ["Lima", "6"]]
    assert [cell.get("text-anchor") for cell in table.parts.cells[0]] == [None, "end"]
    assert len(table.parts.stripes) == 1


def test_a_table_from_a_frame_saves_its_cells_as_data() -> None:
    (again,) = reopened(svg.ui.Table(_Frame()))
    assert again.header == ["City", "Rain"] and again.rows == [["Oslo", 763], ["Lima", 6]]


def test_short_rows_fill_with_empty_cells_and_columns_can_be_sized() -> None:
    table = svg.ui.Table([["a", "b", "c"], ["d"]], column_widths=[40, 50, 60])
    assert table.parts.stripes[0].get("width") == 150
    assert [cell.text_content for cell in table.parts.cells[1]] == ["d", "", ""]


def test_a_stat_says_which_way_it_went_and_whether_that_is_good() -> None:
    def tone(stat: svg.ui.Stat) -> list[str]:
        return stat.parts.change.classes

    assert tone(svg.ui.Stat(1, change=0.1)) == ["role-ui-success-ink"]
    assert tone(svg.ui.Stat(1, change=-0.1)) == ["role-ui-error-ink"]
    assert tone(svg.ui.Stat(1, change="-2", good="down")) == ["role-ui-success-ink"]
    assert tone(svg.ui.Stat(1, change=0)) == ["role-ui-neutral-ink"]
    assert svg.ui.Stat(1, change=-0.034).parts.change[-1].text_content == "-3%"


def test_an_avatar_picks_its_tone_from_the_name() -> None:
    first, second = svg.ui.Avatar("Ada Lovelace"), svg.ui.Avatar("Ada Lovelace")
    assert first.parts.plate.classes == second.parts.plate.classes
    assert svg.ui.Avatar("x", tone="error").parts.plate.classes == ["role-ui-error-soft"]
    assert "initials" not in svg.ui.Avatar().parts


def test_a_partial_star_is_cut_at_the_value() -> None:
    stars = svg.ui.Rating(0.5, out_of=1, size=20)
    (half,) = stars.parts.filled
    assert half.bbox.right == pytest.approx(10)


def test_an_alert_grows_with_its_text_and_keeps_its_width() -> None:
    short, long = svg.ui.Alert("Short"), svg.ui.Alert("A long message " * 12)
    assert box(long).height > box(short).height and box(long).width == box(short).width == 360
    assert [line.text_content for line in svg.ui.Alert("one\ntwo", icon=False).parts.text] == ["one", "two"]


def test_a_chat_thread_puts_received_messages_at_the_start_and_sent_ones_at_the_end() -> None:
    asked = svg.ui.ChatBubble("Are you coming tonight? It starts at eight and there will be cake", time="18:01")
    answered = svg.ui.ChatBubble("On my way!", side="end", time="18:02")
    sticker = svg.ui.ChatBubble(svg.rect(5, 5, 90, 60, fill="gold"), side="end", variant="ghost")
    thread = svg.VStack(asked, answered, sticker, gap=8)
    thread.settle()
    messages = [message for message in thread.children if isinstance(message, svg.Element)]
    assert len(messages) == len(thread.children) == 3
    assert [box(message).width for message in messages] == [320, 320, 320]
    assert box(asked.parts.bubble).x == 0 and box(answered.parts.bubble).right == pytest.approx(320)
    assert box(asked.parts.bubble).width <= 320 * 0.78 + 0.01
    assert len(asked.parts.content) >= 2
    assert all(box(line).width < box(asked.parts.bubble).width for line in asked.parts.content)
    assert asked.parts.content[0].classes == ["role-ui-neutral-ink"]
    assert answered.parts.content[0].classes == ["role-ui-primary-on"]
    tail = box(asked.parts.time).x - box(asked.parts.bubble).x
    assert tail > 0 and box(answered.parts.bubble).right - box(answered.parts.time).right == pytest.approx(tail, abs=1)
    assert box(answered.parts.time).right > box(answered.parts.content).right
    assert "bubble" not in sticker.parts and box(sticker.parts.content).right == pytest.approx(320)
    assert (box(sticker.parts.content).width, box(sticker.parts.content).height) == (90, 60)


@pytest.mark.parametrize(("name", "scheme"), THEMES)
def test_every_component_saves_and_reopens_as_itself_in_every_theme(name: str, scheme: str) -> None:
    with svg.themes.get(name).side(scheme), warnings.catch_warnings():
        warnings.simplefilter("error")
        elements = made()
        again = reopened(*elements)
    assert [type(item) for item in again] == [type(item) for item in elements]


def test_a_card_under_sketch_keeps_its_box_out_of_its_content() -> None:
    with svg.themes.get("sketch"), warnings.catch_warnings():
        warnings.simplefilter("error")
        card = svg.ui.Card(svg.ui.Stat("1,284", title="Signups"), title="This week", width=200)
        (again,) = reopened(card)
    assert isinstance(again, svg.ui.Card) and len(again.slots) == len(card.slots)
