import svgwriter as svg


def _theme():
    return svg.themes.get("default").replace(name="tiles", roles={"tile": {"fill": "#eeeeee", "rx": "6", "ry": "4"}})


def test_role_geometry_is_written_as_attributes_not_css():
    doc = svg.Document(width=100, height=60, theme=_theme())
    tile = doc.rect(10, 10, 50, 30)
    tile.as_role("tile")
    text = doc.to_string()
    assert 'rx="6"' in text and 'ry="4"' in text
    assert "rx:" not in text and "ry:" not in text
    assert "rx" not in tile.attributes


def test_attributes_set_on_the_element_win():
    doc = svg.Document(width=100, height=60, theme=_theme())
    tile = doc.rect(10, 10, 50, 30, rx=2)
    tile.as_role("tile")
    assert 'rx="2"' in doc.to_string()


def test_role_geometry_renders():
    np = __import__("numpy")
    doc = svg.Document(width=100, height=60, theme=_theme())
    doc.rect(10, 10, 50, 30).as_role("tile")
    assert np.asarray(doc.rasterize())[10, 10, 3] == 0


def test_attributes_lists_only_geometry():
    assert _theme().attributes("tile") == {"rx": "6", "ry": "4"}


def test_element_values_beat_the_role_in_either_order():
    before = svg.rect(0, 0, 4, 4, fill="red").as_role("box")
    after = svg.rect(0, 0, 4, 4).as_role("box")
    after.fill = "red"
    updated = svg.rect(0, 0, 4, 4).as_role("box").update(stroke="blue")
    assert before.style["fill"] == after.style["fill"] == "red" and not after.has("fill")
    assert updated.style["stroke"] == "blue"
    after.fill = None
    assert "fill" not in after.style and not after.has("fill")
    plain = svg.rect(0, 0, 4, 4)
    plain.fill = "red"
    assert plain.has("fill") and plain.get("style") is None      # no role: stays an attribute
    fallback = svg.paths.dashed_line(0, 0, 5, 5)
    assert fallback.get("stroke") == "black"                      # a builder fallback the role restyles
    doc = svg.Document.from_string('<svg xmlns="http://www.w3.org/2000/svg"><rect class="role-box" fill="blue" '
                                   'width="1" height="1"/></svg>')
    assert 'fill="blue"' in doc.to_string()                        # read files keep their attributes
