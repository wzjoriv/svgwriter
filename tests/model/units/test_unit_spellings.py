import math

import pytest

import svgwriter as svg

_METRIC = ("meter", "meters", "metre", "metres")


def _metric(prefix):
    return [prefix + base for base in _METRIC]


LENGTHS = {
    "1px": ["px", "pixel", "pixels"],
    "1in": ["in", "inch", "inches"],
    "1pt": ["pt", "point", "points"],
    "1pc": ["pc", "pica", "picas", "pi"],
    "0.001in": ["mil", "thou"],
    "1000mm": ["m", *_metric("")],
    "10000mm": ["dam", *_metric("deca")],
    "100000mm": ["hm", *_metric("hecto")],
    "1000000mm": ["km", *_metric("kilo")],
    "100mm": ["dm", *_metric("deci")],
    "1cm": ["cm", *_metric("centi")],
    "1mm": ["mm", *_metric("milli")],
    "0.001mm": ["um", "µm", "μm", "µ", "μ", "micron", "microns", *_metric("micro")],
    "1e-06mm": ["nm", *_metric("nano")],
    "12in": ["ft", "foot", "feet"],
    "36in": ["yd", "yard", "yards"],
    "63360in": ["mi", "mile", "miles"],
    "1Q": ["q", "Q"],
    "0.05pt": ["twip", "twips"],
}

ANGLES = {
    "1deg": ["deg", "degree", "degrees", "°"],
    "1rad": ["rad", "radian", "radians", "㎭"],
    "1grad": ["grad", "grade", "gradian", "gradians", "gon", "gons"],
    "1turn": ["turn", "turns"],
    "90deg": ["right"],
}

ANGLES_IN_DEGREES = {
    1 / 60: ["'", "′", "min", "minute", "minutes", "arcmin", "arcmins", "arcminute", "arcminutes"],
    1 / 3600: ['"', "″", "sec", "second", "seconds", "arcsec", "arcsecs", "arcsecond", "arcseconds"],
    math.degrees(1e-3): ["mrad", "milliradian", "milliradians"],
    math.degrees(1e-6): ["urad", "µrad", "μrad", "microradian", "microradians"],
    math.degrees(1e-9): ["nrad", "nanoradian", "nanoradians"],
}


@pytest.mark.parametrize(("spelling", "expected"), [(s, e) for e, spellings in LENGTHS.items() for s in spellings])
def test_every_length_spelling_parses_to_its_svg_unit(spelling, expected):
    want = svg.Length.from_string(expected)
    for length in (svg.Length(1, spelling), svg.Length.from_string(f"1{spelling}")):
        assert length.unit == want.unit and length.value == pytest.approx(want.value)


@pytest.mark.parametrize(("spelling", "expected"), [(s, e) for e, spellings in ANGLES.items() for s in spellings])
def test_every_angle_spelling_parses_to_its_unit(spelling, expected):
    assert str(svg.Angle(1, spelling)) == expected == str(svg.Angle.from_string(f"1{spelling}"))


@pytest.mark.parametrize(("spelling", "degrees"), [(s, d) for d, spellings in ANGLES_IN_DEGREES.items() for s in spellings])
def test_small_angle_spellings_keep_degrees_or_radians(spelling, degrees):
    angle = svg.Angle.from_string(f"2{spelling}")
    assert angle.unit in ("deg", "rad") and angle.degrees == pytest.approx(2 * degrees)


def test_right_angle_spelled_out():
    assert svg.Angle(1, "right angle").degrees == 90


@pytest.mark.parametrize(("make", "kind"), [(lambda: svg.Length(1, "cubit"), "length"), (lambda: svg.Angle(1, "cubit"), "angle")])
def test_unknown_unit_names_the_units(make, kind):
    with pytest.raises(ValueError, match=f"unknown {kind} unit 'cubit'; use one of .*spelled-out name"):
        make()
