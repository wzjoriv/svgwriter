"""
Viewport keywords keep their value whichever spelling is used.
"""

import pytest

import svgwriter as svg


@pytest.mark.parametrize("factory", [svg.Svg, svg.Symbol])
@pytest.mark.parametrize("key", ["view_box", "viewBox"])
def test_view_box_keyword_spellings(factory, key):
    element = factory(**{key: "0 0 5 4"})
    assert element.view_box == svg.ViewBox(0, 0, 5, 4)
    assert 'viewBox="0 0 5 4"' in element.to_string()
