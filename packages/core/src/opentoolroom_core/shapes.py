# SPDX-License-Identifier: Apache-2.0
"""Lines and curves on a page."""

import ctypes
import math
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import pypdfium2.raw as raw

from .characters import PageView
from .geometry import Box, Point, around

CURVE_STEPS = 6  # Straight pieces for one curve. Enough to tell a circle from a box
Matrix = tuple[float, float, float, float, float, float]


@dataclass(frozen=True, slots=True)
class Stroke:
    """One unbroken line on the page, straight, bent or curved."""

    points: tuple[Point, ...]
    filled: bool = False
    box: Box = field(init=False, repr=False, compare=False)  # Asked for very often, so it is worked out once

    def __post_init__(self) -> None:
        object.__setattr__(self, "box", around(self.points))

    @property
    def pieces(self) -> Iterator[tuple[Point, Point]]:
        return zip(self.points, self.points[1:], strict=False)


def read_strokes(page: Any, view: PageView) -> list[Stroke]:
    found: list[Stroke] = []
    for i in range(raw.FPDFPage_CountObjects(page)):
        _read(raw.FPDFPage_GetObject(page, i), (1, 0, 0, 1, 0, 0), view, found, depth=0)
    return found


def _read(item: Any, outer: Matrix, view: PageView, found: list[Stroke], depth: int) -> None:
    kind = raw.FPDFPageObj_GetType(item)
    if kind not in (raw.FPDF_PAGEOBJ_PATH, raw.FPDF_PAGEOBJ_FORM):
        return
    own = raw.FS_MATRIX()
    raw.FPDFPageObj_GetMatrix(item, own)
    matrix = _join((own.a, own.b, own.c, own.d, own.e, own.f), outer)
    if kind == raw.FPDF_PAGEOBJ_FORM:
        if depth < 8:  # Forms can hold forms. A file could nest them without end
            for i in range(raw.FPDFFormObj_CountObjects(item)):
                _read(raw.FPDFFormObj_GetObject(item, i), matrix, view, found, depth + 1)
        return
    fill, line = ctypes.c_int(), ctypes.c_int()
    raw.FPDFPath_GetDrawMode(item, fill, line)
    if not _can_be_seen(item, bool(fill.value), bool(line.value)):
        return
    filled = bool(fill.value)
    points: list[Point] = []
    curve: list[Point] = []
    x, y = ctypes.c_float(), ctypes.c_float()
    a, b, c, d, e, f = matrix
    for i in range(raw.FPDFPath_CountSegments(item)):
        segment = raw.FPDFPath_GetPathSegment(item, i)
        raw.FPDFPathSegment_GetPoint(segment, x, y)
        point = view.point(a * x.value + c * y.value + e, b * x.value + d * y.value + f)
        step = raw.FPDFPathSegment_GetType(segment)
        if step == raw.FPDF_SEGMENT_MOVETO:
            _keep(points, filled, found)
            points = [point]
        elif step == raw.FPDF_SEGMENT_BEZIERTO and points:
            curve.append(point)
            if len(curve) == 3:
                points += _bend(points[-1], *curve)
                curve = []
        else:
            points.append(point)
        if raw.FPDFPathSegment_GetClose(segment) and points:
            points.append(points[0])
    _keep(points, filled, found)


def _can_be_seen(item: Any, filled: bool, drawn: bool) -> bool:
    """False for white shapes. Some programs lay one behind each text, and it is no box around the text."""
    red, green, blue, cover = (ctypes.c_uint() for _ in range(4))
    for used, ask in ((filled, raw.FPDFPageObj_GetFillColor), (drawn, raw.FPDFPageObj_GetStrokeColor)):
        if used and not ask(item, red, green, blue, cover):
            return True  # A colour that pdfium cannot name
        if used and cover.value and min(red.value, green.value, blue.value) < 250:
            return True
    return False


def _keep(points: list[Point], filled: bool, found: list[Stroke]) -> None:
    if len(points) > 1 and all(math.isfinite(v) for p in points for v in p):
        found.append(Stroke(tuple(points), filled))


def _join(inner: Matrix, outer: Matrix) -> Matrix:
    a, b, c, d, e, f = inner
    p, q, r, s, t, u = outer
    return a * p + b * r, a * q + b * s, c * p + d * r, c * q + d * s, e * p + f * r + t, e * q + f * s + u


def _bend(start: Point, one: Point, two: Point, end: Point) -> list[Point]:
    points = []
    for i in range(1, CURVE_STEPS + 1):
        t = i / CURVE_STEPS
        k = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3)
        points.append(
            (
                k[0] * start[0] + k[1] * one[0] + k[2] * two[0] + k[3] * end[0],
                k[0] * start[1] + k[1] * one[1] + k[2] * two[1] + k[3] * end[1],
            )
        )
    return points
