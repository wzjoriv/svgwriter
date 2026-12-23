"""svg.charts.ColorBar: ticks over a colormap's domain, both directions, its layout box and saving with the colormap."""

from __future__ import annotations

import pytest

import svgwriter as svg
from tests.library.charts._helpers import texts

HEAT = svg.colors.Colormap(["#3b4cc0", "#f6e27a", "#d9483b"], stops=[-10, 10, 30], space="oklab")


def _written(element: svg.Element) -> str:
    doc = svg.Document()
    doc.add(element)
    return doc.to_string()


def test_the_ticks_run_over_the_colormaps_domain_or_the_one_given() -> None:
    assert texts(svg.charts.ColorBar(HEAT)) == ["-10", "0", "10", "20", "30"]
    assert texts(svg.charts.ColorBar("viridis", domain=(0, 100), size=400, format="{:.0f}%")) == [
        "0%", "20%", "40%", "60%", "80%", "100%"]


def test_the_bar_is_filled_with_the_colormaps_gradient() -> None:
    written = _written(svg.charts.ColorBar(HEAT))
    stops = str(HEAT.gradient()).split("<stop")[1:]
    assert written.count("<stop") == len(stops) and all(stop.split("/>")[0] in written for stop in stops)


def test_a_vertical_bar_runs_bottom_to_top_with_labels_to_its_right() -> None:
    bar = svg.charts.ColorBar(HEAT, direction="vertical", size=150, thickness=12)
    assert 'x1="0.5" y1="1" x2="0.5" y2="0"' in _written(bar)
    labels = bar.find_all("text")
    assert labels[0].text_content == "-10" and labels[0].bbox.y > labels[-1].bbox.y
    box = bar.bbox
    assert box is not None and box.height == pytest.approx(150, abs=10) and box.width > 12


def test_the_layout_box_holds_the_bar_and_itstexts() -> None:
    bar = svg.charts.ColorBar(HEAT, size=180, label="Temperature")
    stack = svg.VStack(svg.rect(0, 0, 10, 10), bar)
    box = stack.bbox
    assert box is not None and box.height > 10 + svg.Theme.current().dimension("chart.colorbar.thickness") + 20


def test_an_unknown_direction_or_colormap_raises() -> None:
    with pytest.raises(ValueError, match="direction"):
        svg.charts.ColorBar(direction="diagonal").draw()  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="viridis"):
        svg.charts.ColorBar("viridiss").draw()


def test_a_saved_bar_reopens_with_its_colormap() -> None:
    doc = svg.Document()
    doc.add(svg.charts.ColorBar(HEAT, label="°C"))
    reopened = [node for node in svg.Document.from_string(doc.to_string()).root
                if isinstance(node, svg.charts.ColorBar)]
    assert reopened and reopened[0].colormap == HEAT and reopened[0].label == "°C"


def test_a_bar_saved_with_the_former_ramp_name_still_reopens() -> None:
    doc = svg.Document()
    doc.add(svg.charts.ColorBar(HEAT, label="°C"))
    old = doc.to_string().replace("&quot;colormap&quot;", "&quot;ramp&quot;").replace("$colormap", "$ramp")
    assert "$ramp" in old
    reopened = [node for node in svg.Document.from_string(old).root if isinstance(node, svg.charts.ColorBar)]
    assert reopened and reopened[0].colormap == HEAT


def test_a_scatter_colored_by_values_gives_its_bar() -> None:
    chart = svg.charts.Scatter([1, 2, 3], [3, 1, 2], color=[10, 20, 40], colormap=HEAT)
    bar = chart.colorbar(direction="vertical")
    assert bar.colormap == HEAT and bar.domain == (10.0, 40.0) and bar.direction == "vertical"
    with pytest.raises(ValueError, match="color values"):
        svg.charts.Scatter([1, 2], [3, 4]).colorbar()
