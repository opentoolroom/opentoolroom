# SPDX-License-Identifier: Apache-2.0
"""The sign in the first cell of a GD&T frame, when it is drawn as lines.

Only shapes that are certain count. The rest stays an unread sign.
"""

import math

from .characters import UNREAD
from .geometry import Point, around, circle_of, slope_of, to_piece
from .line_work import Line, Shape


def frame_sign(shape: Shape) -> str:
    whole = _closed([list(s) for s in {tuple(s) for s in shape}])  # Some lines are drawn several times
    rounds = [c for s in whole if (c := circle_of(s))]
    lines = [(s[i], s[i + 1]) for s in whole if len(s) < 8 for i in range(len(s) - 1)]
    lines = [p for p in lines if math.dist(*p) > 0.05]
    if len(rounds) + sum(len(s) < 8 for s in whole) != len(whole):
        return UNREAD  # A curve that is no circle
    left, low, right, high = around(p for s in whole for p in s)
    wide, tall = right - left, high - low
    flat = [p for p in lines if min(slope_of(*p), 180 - slope_of(*p)) < 3]
    upright = [p for p in lines if abs(slope_of(*p) - 90) < 3]
    if not rounds:
        if len(lines) == len(flat) == 1 and wide > 0.5:
            return "⏤"
        if len(lines) == 2 and len(flat) == len(upright) == 1 and _stands_on(upright[0], flat[0], low, tall):
            return "⏊"
        if len(lines) == 2 and not flat and not upright and _parallel(*lines) and _side_by_side(*lines):
            return "∥"
        if len(lines) == 4 and len(flat) == 2 and not upright and _is_loop(lines):
            sloping = [p for p in lines if p not in flat]
            return "⏥" if _parallel(*sloping) and 0.8 < math.dist(*flat[0]) / tall < 5 else UNREAD
        return UNREAD
    if not lines:
        if len(rounds) == 1:
            return "○" if rounds[0][1] > 0.25 else UNREAD
        if len(rounds) == 2:
            (a, small), (b, large) = sorted(rounds, key=lambda r: r[1])
            return "◎" if math.dist(a, b) < 0.1 * large and 0.3 < small / large < 0.85 else UNREAD
        return UNREAD
    if len(rounds) == 1 and len(lines) == 2:
        (x, y), radius = rounds[0]
        if len(flat) == len(upright) == 1:
            through = all(to_piece((x, y), *s) < 0.15 * radius for s in lines)
            beyond = all(min(math.dist(p, (x, y)) for p in s) > 1.1 * radius for s in lines)
            return "⌖" if through and beyond else UNREAD
        if not flat and not upright and _parallel(*lines):
            apart = [to_piece((x, y), *s) / radius for s in lines]
            between = _side(*lines[0], (x, y)) * _side(*lines[1], (x, y)) < 0
            return "⌭" if between and all(0.8 < d < 1.5 for d in apart) else UNREAD
    return UNREAD


def _closed(strokes: list[list[Point]]) -> list[list[Point]]:
    """Joins two arcs that meet at both ends. Many programs draw a circle as two halves."""
    arcs = [s for s in strokes if len(s) >= 8]
    rest = [s for s in strokes if len(s) < 8]
    while arcs:
        one = arcs.pop()
        for other in arcs:
            near = 0.03
            if math.dist(one[-1], one[0]) < near:
                break
            if math.dist(one[-1], other[0]) < near and math.dist(other[-1], one[0]) < near:
                arcs.remove(other)
                one = one + other[1:]
                break
            if math.dist(one[-1], other[-1]) < near and math.dist(other[0], one[0]) < near:
                arcs.remove(other)
                one = one + other[::-1][1:]
                break
        rest.append(one)
    return rest


def _is_loop(lines: list[Line]) -> bool:
    ends = [p for line in lines for p in line]
    return all(sum(math.dist(p, q) < 0.03 for q in ends) == 2 for p in ends)


def _stands_on(stem: Line, foot: Line, low: float, tall: float) -> bool:
    middle = (foot[0][0] + foot[1][0]) / 2
    even = abs(stem[0][0] - middle) < 0.1 * math.dist(*foot)
    return even and abs(foot[0][1] - low) < 0.08 and math.dist(*stem) > 0.9 * tall and math.dist(*foot) > 0.5


def _parallel(one: Line, two: Line) -> bool:
    a, b = slope_of(*one), slope_of(*two)
    return abs(a - b) < 3 and 45 <= a <= 80 and abs(math.dist(*one) - math.dist(*two)) < 0.1 * math.dist(*one)


def _side_by_side(one: Line, two: Line) -> bool:
    level = abs(min(one[0][1], one[1][1]) - min(two[0][1], two[1][1])) < 0.1
    apart = abs((one[0][0] + one[1][0]) - (two[0][0] + two[1][0])) / 2
    return level and 0.1 < apart < 0.8 and math.dist(*one) > 0.5


def _side(a: Point, b: Point, p: Point) -> float:
    (a, b) = sorted((a, b), key=lambda q: q[1])
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
