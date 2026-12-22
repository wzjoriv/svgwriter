from __future__ import annotations

import math
import re

import pytest
import skia

import svgwriter as svg
from svgwriter import ops
from svgwriter._internal._backend import active
from svgwriter._internal._backend._canvaskit._path import commands_of

from .skia_adapter import to_commands

NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:e-?\d+)?")
TOLERANCE = 2e-3

CASES = {
    "union": lambda: ops.union(svg.circle(10, 10, 8), svg.rect(5, 5, 20, 10)),
    "intersection": lambda: ops.intersection(svg.circle(10, 10, 8), "M0 0 L30 30 L0 30 Z"),
    "difference": lambda: ops.difference(svg.rect(0, 0, 20, 20), svg.circle(10, 10, 5)),
    "simplify even-odd": lambda: ops.simplify(svg.Path("M0 0 L10 10 L10 0 L0 10 Z").set("fill-rule", "evenodd")),
    "length": lambda: ops.length(svg.circle(0, 0, 10)),
    "at_length on an arc": lambda: ops.at_length("M0 0 A10 10 0 0 1 20 0", 7),
    "between": lambda: ops.between(svg.ellipse(0, 0, 10, 5), 3, 20),
    "exact_bbox": lambda: ops.exact_bbox("M0 0 C10 -10 20 10 30 0"),
    "contains": lambda: ops.contains(svg.circle(5, 5, 5), 5, 5),
    "stroked": lambda: ops.stroked("M0 0 Q10 10 20 0", 2, cap="round", join="round"),
    "stroked square bevel": lambda: ops.stroked("M0 0 L10 0 L10 10", 3, cap="square", join="bevel"),
    "dash": lambda: ops.dash(svg.circle(0, 0, 10), 5, 3, offset=1),
    "dash negative offset": lambda: ops.dash(svg.line(0, 0, 50, 0), 4, 2, offset=-7),
    "roughen": lambda: ops.roughen(svg.rect(0, 0, 40, 20), 4, 1, seed=3),
    "roughen open": lambda: ops.roughen(svg.Path("M0 0 Q30 30 60 0"), 3, 2, seed=11),
    "stamp rotate": lambda: ops.stamp(svg.Path("M0 0 Q50 40 100 0"), svg.circle(0, 0, 2), 10),
    "stamp translate": lambda: ops.stamp(svg.line(0, 0, 100, 0), svg.rect(-1, -1, 2, 2), 10, orient="translate"),
    "stamp morph": lambda: ops.stamp(svg.Path("M0 0 Q50 40 100 0"), svg.rect(0, -1, 8, 2), 10, orient="morph",
                                     offset=3),
    "taper": lambda: ops.taper(svg.line(0, 0, 100, 0), 0, 10, 0),
    "arc round trip": lambda: ops.from_skia(ops.to_skia(svg.PathData("M0 0 A5 5 0 1 0 10 0 Z"))),
    "sample_frames": lambda: ops.sample_frames(svg.circle(0, 0, 10), 5),
    "frame_at_length": lambda: ops.frame_at_length("M0 0 C10 -10 20 10 30 0", 12),
    "offset closed": lambda: ops.offset(svg.polygon([(0, 0), (40, 0), (40, 30), (20, 8), (0, 30)]), -2),
    "offset open round": lambda: ops.offset("M0 0 L30 0 L30 30 Q40 40 60 30", 3, join="round"),
    "element contains": lambda: svg.rect(0, 0, 10, 10).contains(5, 5),
}


def _close(skia_text: str, canvaskit_text: str) -> bool:
    if NUMBER.sub("#", skia_text) != NUMBER.sub("#", canvaskit_text):
        return False
    pairs = zip(NUMBER.findall(skia_text), NUMBER.findall(canvaskit_text), strict=True)
    return all(math.isclose(float(a), float(b), rel_tol=TOLERANCE, abs_tol=TOLERANCE) for a, b in pairs)


@pytest.fixture(scope="module")
def through_skia() -> dict[str, str]:
    return {name: str(case()) for name, case in CASES.items()}


@pytest.mark.parametrize("name", list(CASES))
def test_geometry_through_canvaskit_matches_skia(canvaskit: object, through_skia: dict[str, str], name: str) -> None:
    result = str(CASES[name]())
    assert _close(through_skia[name], result), f"skia: {through_skia[name][:200]}\ncanvaskit: {result[:200]}"


def _both(build):
    """The same building steps on a ``skia.Path`` and on the CanvasKit backend's Path, as command lists."""
    reference, ours = skia.Path(), active("drawing").Path()
    build(reference)
    build(ours)
    return to_commands(reference), commands_of(ours), reference, ours


BUILDS = {
    "a move after a move replaces it": lambda p: p.moveTo(1, 1).moveTo(2, 2).lineTo(3, 3),
    "a line first starts at the origin": lambda p: p.lineTo(4, 5),
    "a line after a close starts at the last move": lambda p: p.moveTo(2, 2).lineTo(3, 3).close().lineTo(5, 5),
    "a second close adds nothing": lambda p: p.moveTo(0, 0).lineTo(1, 0).close().close(),
    "a lone move closes": lambda p: p.moveTo(3, 3).close(),
    "conics of weight 1 are quadratics": lambda p: p.moveTo(0, 0).conicTo(1, 2, 3, 4, 1).conicTo(5, 5, 6, 0, 0.5),
    "a conic without weight is a line": lambda p: p.moveTo(0, 0).conicTo(1, 2, 3, 4, 0),
    "cubics and quadratics": lambda p: p.moveTo(0, 0).quadTo(1, 2, 3, 4).cubicTo(5, 6, 7, 8, 9, 0),
    "arcs": lambda p: p.moveTo(0, 0).arcTo(5, 3, 30, skia.Path.ArcSize.kLarge_ArcSize, skia.PathDirection.kCCW, 8, 2),
    "an arc first": lambda p: p.arcTo(5, 5, 0, skia.Path.ArcSize.kSmall_ArcSize, skia.PathDirection.kCW, 8, 0),
    "an arc with no radius is a line": lambda p: p.moveTo(0, 0).arcTo(0, 5, 0, skia.Path.ArcSize.kSmall_ArcSize,
                                                                    skia.PathDirection.kCW, 8, 0),
    "coordinates round to single precision": lambda p: p.moveTo(0.1, 1 / 3).lineTo(math.pi, 1e-9),
}


@pytest.mark.parametrize("name", list(BUILDS))
def test_paths_record_the_same_verbs_and_points_as_skia(canvaskit: object, name: str) -> None:
    reference, ours, skia_path, path = _both(BUILDS[name])
    assert ours == pytest.approx(reference, abs=1e-6)
    assert path.countVerbs() == skia_path.countVerbs()
    assert path.countPoints() == skia_path.countPoints()
    assert path.getSegmentMasks() == skia_path.getSegmentMasks()
    assert tuple(path.getBounds()) == pytest.approx(tuple(skia_path.getBounds()), abs=1e-6)
    assert tuple(path.getPoint(1)) == pytest.approx(tuple(skia_path.getPoint(1)), abs=1e-6)


def test_raw_iteration_gives_the_previous_point_first(canvaskit: object) -> None:
    sk = active("drawing")
    path = sk.Path().moveTo(1, 2).lineTo(3, 4).conicTo(5, 6, 7, 8, 0.5).close()
    iterator = sk.Path.RawIter(path)
    seen = []
    while (step := iterator.next())[0] != sk.Path.Verb.kDone_Verb:
        seen.append((step[0].name, [tuple(point) for point in step[1]]))
    assert seen[:3] == [("kMove_Verb", [(1, 2)]), ("kLine_Verb", [(1, 2), (3, 4)]),
                        ("kConic_Verb", [(3, 4), (5, 6), (7, 8)])]
    assert seen[3][0] == "kClose_Verb"
    assert iterator.conicWeight() == 0.5


def test_building_and_reading_paths_never_calls_canvaskit(canvaskit) -> None:
    sk = active("drawing")
    path = sk.Path().moveTo(0, 0).lineTo(5, 0).quadTo(5, 5, 0, 5).close()
    path.addPath(sk.Path(path), 3, 4)
    path.transform(sk.Matrix.Scale(2, 2))
    path.getBounds(), path.countPoints(), list(sk.Path.RawIter(path).next())
    assert canvaskit.calls == []


@pytest.mark.parametrize("matrix", [skia.Matrix.Translate(3, 4), skia.Matrix.MakeAll(1, 2, 3, 4, 5, 6, 0, 0, 1)])
def test_adding_moved_and_mapped_paths_matches_skia(canvaskit: object, matrix: skia.Matrix) -> None:
    sk = active("drawing")
    values = [matrix.get(index) for index in range(9)]

    def build(path, shape=None):
        source = type(path)()
        source.moveTo(0, 0).lineTo(4, 0).conicTo(4, 4, 0, 4, 0.7).close()
        path.moveTo(9, 9).lineTo(10, 10)
        path.addPath(source, 1.5, -2)
        path.addPath(source, matrix if isinstance(path, skia.Path) else sk.Matrix(values))
        return path

    reference, ours = skia.Path(), sk.Path()
    assert commands_of(build(ours)) == pytest.approx(to_commands(build(reference)), abs=1e-5)


def test_conics_split_into_quadratics_as_skia_splits_them(canvaskit: object) -> None:
    sk = active("drawing")
    for weight, level in [(0.7, 1), (0.3, 3), (2.5, 2), (0.9, 5)]:
        start, control, end = (0, 0), (10, -3), (12, 9)
        reference = skia.Path.ConvertConicToQuads(skia.Point(*start), skia.Point(*control), skia.Point(*end), weight,
                                                  level)
        ours = sk.Path.ConvertConicToQuads(sk.Point(*start), sk.Point(*control), sk.Point(*end), weight, level)
        assert [value for point in ours for value in point] == pytest.approx(
            [value for point in reference for value in point], abs=1e-4)


def test_fill_types_and_their_limits(canvaskit: object) -> None:
    sk = active("drawing")
    path = sk.Path()
    path.setFillType(sk.PathFillType.kEvenOdd)
    assert path.getFillType() == sk.PathFillType.kEvenOdd
    with pytest.raises(ImportError, match="inverse PathFillType is not supported through CanvasKit yet"):
        path.setFillType(sk.PathFillType.kInverseWinding)


def test_boolean_results_and_failures(canvaskit: object) -> None:
    sk = active("drawing")
    square = sk.Path().moveTo(0, 0).lineTo(10, 0).lineTo(10, 10).lineTo(0, 10).close()
    moved = sk.Path(square)
    moved.offset(5, 0)
    union = sk.Op(square, moved, sk.PathOp.kUnion_PathOp)
    assert tuple(union.computeTightBounds()) == (0, 0, 15, 10)
    assert sk.Simplify(square).countVerbs() == 5
    assert sk.AsWinding(square) == square
    assert union.contains(12, 5) and not union.contains(16, 5)


def test_measuring_matches_skia(canvaskit: object) -> None:
    sk = active("drawing")
    reference = skia.Path()
    reference.moveTo(0, 0); reference.lineTo(10, 0); reference.lineTo(10, 10); reference.close()
    reference.moveTo(20, 0); reference.lineTo(20, 0)
    reference.moveTo(30, 0); reference.quadTo(35, 10, 40, 0)
    path = sk.Path().moveTo(0, 0).lineTo(10, 0).lineTo(10, 10).close()
    path.moveTo(20, 0).lineTo(20, 0).moveTo(30, 0).quadTo(35, 10, 40, 0)
    expected, measured = skia.PathMeasure(reference, False, 1), sk.PathMeasure(path, False, 1)
    while True:
        assert measured.getLength() == pytest.approx(expected.getLength())
        assert measured.isClosed() == expected.isClosed()
        for distance in (-1, 0, 3.5, 12, 1000):
            (point, tangent), (want_point, want_tangent) = measured.getPosTan(distance), expected.getPosTan(distance)
            assert (*point, *tangent) == pytest.approx((*want_point, *want_tangent), abs=1e-5)
        for start, stop, move in [(1, 6, True), (2, 20, False), (5, 4, True)]:
            piece, want = sk.Path().moveTo(-1, -1), skia.Path()
            want.moveTo(-1, -1)
            assert measured.getSegment(start, stop, piece, move) == expected.getSegment(start, stop, want, move)
            assert commands_of(piece) == pytest.approx(to_commands(want), abs=1e-5)
        more = measured.nextContour()
        assert more == expected.nextContour()
        if not more:
            break
    assert measured.getPosTan(0) is None and not measured.getSegment(0, 1, sk.Path(), True)


def test_an_empty_path_measures_nothing(canvaskit) -> None:
    sk = active("drawing")
    measure = sk.PathMeasure(sk.Path(), False)
    assert measure.getLength() == 0 and not measure.nextContour() and not measure.isClosed()
    assert canvaskit.calls == []


def test_the_matrix_along_a_path_turns_with_it(canvaskit: object) -> None:
    sk = active("drawing")
    measure = sk.PathMeasure(sk.Path().moveTo(0, 0).lineTo(0, 10), False)
    assert tuple(measure.getMatrix(4).mapXY(1, 0)) == pytest.approx((0, 5))


def _effect_results(make_skia, make_ours, source_steps, record=None):
    sk = active("drawing")
    reference, ours = skia.Path(), sk.Path()
    source_steps(reference)
    source_steps(ours)
    want, got = skia.Path(), sk.Path()
    applied = make_skia().filterPath(want, reference, skia.StrokeRec(record or skia.StrokeRec.kHairline_InitStyle),
                                     None)
    ours_applied = make_ours(sk).filterPath(got, ours, sk.StrokeRec(record or sk.StrokeRec.kHairline_InitStyle), None)
    return applied, ours_applied, to_commands(want), commands_of(got)


def _ring(path):
    path.moveTo(0, 0)
    path.cubicTo(20, -10, 40, 10, 50, 0)
    path.lineTo(50, 30)
    path.close()
    path.moveTo(60, 0)
    path.quadTo(80, 20, 100, 0)


@pytest.mark.parametrize(("intervals", "phase"), [([5, 3], 0), ([5, 3], 2), ([5, 3, 1, 2], -9), ([4, 0], 100),
                                                  ([0, 3], 1), ([2, 2], 4)])
def test_dashes_match_skia(canvaskit: object, intervals: list[float], phase: float) -> None:
    applied, ours, want, got = _effect_results(lambda: skia.DashPathEffect.Make(intervals, phase),
                                               lambda sk: sk.DashPathEffect.Make(intervals, phase), _ring)
    assert applied == ours
    assert got == pytest.approx(want, abs=2e-3)


@pytest.mark.parametrize(("intervals", "phase"), [([5], 0), ([5, -1], 0), ([0, 0], 0), ([1, 2, 3], 0),
                                                  ([1, 1], math.inf)])
def test_invalid_dashes_make_nothing(canvaskit: object, intervals: list[float], phase: float) -> None:
    sk = active("drawing")
    assert skia.DashPathEffect.Make(intervals, phase) is None
    assert sk.DashPathEffect.Make(intervals, phase) is None


def test_dashes_skip_filled_paths(canvaskit: object) -> None:
    applied, ours, _, got = _effect_results(lambda: skia.DashPathEffect.Make([2, 2], 0),
                                            lambda sk: sk.DashPathEffect.Make([2, 2], 0), _ring,
                                            skia.StrokeRec.kFill_InitStyle)
    assert applied is ours is False and got == []


@pytest.mark.parametrize(("segment", "deviation", "seed"), [(4, 1, 0), (3, 2.5, 7), (40, 1, 1), (2, 0, 3)])
@pytest.mark.parametrize("filled", [False, True])
def test_roughening_matches_skia(canvaskit: object, segment: float, deviation: float, seed: int,
                                 filled: bool) -> None:
    record = skia.StrokeRec.kFill_InitStyle if filled else None
    applied, ours, want, got = _effect_results(lambda: skia.DiscretePathEffect.Make(segment, deviation, seed),
                                               lambda sk: sk.DiscretePathEffect.Make(segment, deviation, seed),
                                               _ring, record)
    assert applied == ours
    assert got == pytest.approx(want, abs=2e-3)


def test_too_short_pieces_make_no_roughening(canvaskit: object) -> None:
    sk = active("drawing")
    assert sk.DiscretePathEffect.Make(0, 1, 0) is None
    assert sk.DiscretePathEffect.Make(math.nan, 1, 0) is None


def _stamp(path):
    path.moveTo(-1, -1)
    path.lineTo(2, -1)
    path.quadTo(3, 0, 2, 1)
    path.lineTo(-1, 1)
    path.close()


@pytest.mark.parametrize("style", ["kTranslate_Style", "kRotate_Style", "kMorph_Style"])
@pytest.mark.parametrize(("advance", "phase"), [(7, 0), (9, 3), (6, -2), (5, 12)])
def test_stamping_matches_skia(canvaskit: object, style: str, advance: float, phase: float) -> None:
    def make_skia():
        shape = skia.Path()
        _stamp(shape)
        return skia.Path1DPathEffect.Make(shape, advance, phase, getattr(skia.Path1DPathEffect, style))

    def make_ours(sk):
        shape = sk.Path()
        _stamp(shape)
        return sk.Path1DPathEffect.Make(shape, advance, phase, getattr(sk.Path1DPathEffect, style))

    applied, ours, want, got = _effect_results(make_skia, make_ours, _ring)
    assert applied == ours
    assert got == pytest.approx(want, abs=2e-3)


def test_stamping_needs_a_shape_and_a_step(canvaskit: object) -> None:
    sk = active("drawing")
    shape = sk.Path().moveTo(0, 0).lineTo(1, 1)
    assert sk.Path1DPathEffect.Make(sk.Path(), 5, 0, sk.Path1DPathEffect.kRotate_Style) is None
    assert sk.Path1DPathEffect.Make(shape, 0, 0, sk.Path1DPathEffect.kRotate_Style) is None


@pytest.mark.parametrize("cap", ["kButt_Cap", "kRound_Cap", "kSquare_Cap"])
@pytest.mark.parametrize("join", ["kMiter_Join", "kRound_Join", "kBevel_Join"])
def test_stroke_outlines_match_skia(canvaskit: object, cap: str, join: str) -> None:
    sk = active("drawing")
    reference, ours = skia.Path(), sk.Path()
    _ring(reference)
    _ring(ours)
    want, got = skia.Path(), sk.Path()
    paint = skia.Paint(Style=skia.Paint.kStroke_Style, StrokeWidth=3, StrokeCap=getattr(skia.Paint, cap),
                       StrokeJoin=getattr(skia.Paint, join), StrokeMiter=2)
    assert paint.getFillPath(reference, want)
    assert sk.Paint(Style=sk.Paint.kStroke_Style, StrokeWidth=3, StrokeCap=getattr(sk.Paint, cap),
                    StrokeJoin=getattr(sk.Paint, join), StrokeMiter=2).getFillPath(ours, got)
    assert commands_of(got) == pytest.approx(to_commands(want), abs=1e-4)
    record = sk.StrokeRec(sk.StrokeRec.kFill_InitStyle)
    record.setStrokeStyle(3)
    record.setStrokeParams(getattr(sk.Paint, cap), getattr(sk.Paint, join), 2)
    again = sk.Path()
    assert record.applyToPath(again, ours) and again == got


def test_filling_and_hairlines_keep_the_path(canvaskit: object) -> None:
    sk = active("drawing")
    path, result = sk.Path().moveTo(0, 0).lineTo(5, 5), sk.Path()
    assert sk.Paint().getFillPath(path, result) and result == path
    assert not sk.Paint(Style=sk.Paint.kStroke_Style).getFillPath(path, result) and result == path
    record = sk.StrokeRec(sk.StrokeRec.kHairline_InitStyle)
    assert record.isHairlineStyle() and not record.applyToPath(result, path)


def test_values_behave_as_skia(canvaskit: object) -> None:
    sk = active("drawing")
    rect, want = sk.Rect(1, 2, 3, 4), skia.Rect(1, 2, 3, 4)
    assert rect.intersect(sk.Rect(2, 3, 9, 9)) == want.intersect(skia.Rect(2, 3, 9, 9))
    assert tuple(rect) == tuple(want)
    assert not rect.intersect(sk.Rect(50, 50, 60, 60)) and tuple(rect) == tuple(want)
    assert tuple(sk.Rect.MakeXYWH(1, 2, 3, 4)) == tuple(skia.Rect.MakeXYWH(1, 2, 3, 4))
    assert sk.Rect.MakeEmpty().isEmpty() and sk.IRect.MakeLTRB(1, 2, 3, 4).width() == 2
    assert tuple(sk.IRect.MakeWH(2.0, 3.0)) == (0, 0, 2, 3)
    matrix = sk.Matrix.Translate(1, 2).preConcat(sk.Matrix.Scale(2, 3))
    reference = skia.Matrix.Translate(1, 2).preConcat(skia.Matrix.Scale(2, 3))
    assert [matrix.get(index) for index in range(9)] == [reference.get(index) for index in range(9)]
    inverse, want_inverse = sk.Matrix(), skia.Matrix()
    assert matrix.invert(inverse) and reference.invert(want_inverse)
    assert [inverse.get(index) for index in range(9)] == pytest.approx([want_inverse.get(i) for i in range(9)])
    assert tuple(matrix.mapRect(sk.Rect(0, 0, 1, 1))) == tuple(reference.mapRect(skia.Rect(0, 0, 1, 1)))
    assert not sk.Matrix.Scale(0, 1).invert(sk.Matrix())
    assert tuple(sk.Point3(1, 2, 3)) == (1, 2, 3) and tuple(sk.ISize(2, 3)) == (2, 3)
    assert sk.IPoint(1, 2) == sk.IPoint(1, 2) and tuple(sk.Size(1.5, 2)) == (1.5, 2)


def test_missing_methods_say_they_are_not_supported_yet(canvaskit: object) -> None:
    sk = active("drawing")
    with pytest.raises(ImportError, match=r"^Path\.isConvex is not supported through CanvasKit yet$"):
        sk.Path().isConvex()
    with pytest.raises(ImportError, match=r"^Matrix\.setRotate is not supported through CanvasKit yet$"):
        sk.Matrix().setRotate(3)
    with pytest.raises(ImportError, match=r"^Path\.Polygon is not supported through CanvasKit yet$"):
        sk.Path.Polygon  # noqa: B018
    with pytest.raises(ImportError, match=r"^Paint\(ImageFilter=\.\.\.\) is not supported through CanvasKit yet$"):
        sk.Paint(ImageFilter=None)
    with pytest.raises(AttributeError):
        sk.Path().__array__  # noqa: B018
