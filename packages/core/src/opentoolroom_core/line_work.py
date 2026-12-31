# SPDX-License-Identifier: Apache-2.0
"""Small shapes beside text that are lines of the drawing and no signs, and signs that are drawn as filled pieces.

In every shape, up is up and 1 is the size of the text beside it.
"""

import math
from collections.abc import Sequence

from .geometry import Point, around, circle_of, slope_of

Shape = Sequence[Sequence[Point]]
Line = tuple[Point, Point]


def is_hole(shape: Shape) -> bool:
    """A small circle with centre lines through its middle in two directions, and nothing else.

    A larger one looks the same as the sign for position, so it stays an unread sign.
    """
    rounds = [c for s in shape if (c := circle_of(s))]
    lines = [(s[0], s[1]) for s in shape if len(s) == 2 and math.dist(*s) > 0.01]
    if not rounds or len(rounds) + sum(len(s) == 2 for s in shape) != len(shape):
        return False
    (x, y), radius = rounds[0]
    if radius > 0.2:
        return False
    if any(math.dist(centre, (x, y)) > 0.1 * radius for centre, _ in rounds):
        return False
    if any(_off((x, y), line) > 0.15 * radius for line in lines):
        return False
    slopes = [slope_of(*line) for line in lines]
    return any(abs(abs(a - b) - 90) < 3 for a in slopes for b in slopes)


def is_dimension_arrow(shape: Shape) -> bool:
    """A long arrow along the text, with nothing but its own line and the line that it points at."""
    lines = [s for s in shape if len(s) == 2]
    heads = [corners for s in shape if len(s) > 2 and (corners := _corners(s))]
    if not heads or len(lines) + len(heads) != len(shape):
        return False
    if any(5 < slope_of(s[0], s[1]) < 85 or 95 < slope_of(s[0], s[1]) < 175 for s in lines):
        return False
    for a, b, c in heads:
        base, tip = min(((a, b), c), ((b, c), a), ((a, c), b), key=lambda p: math.dist(*p[0]))
        middle = (base[0][0] + base[1][0]) / 2, (base[0][1] + base[1][1]) / 2
        slope = slope_of(middle, tip)
        # The sign for a taper is a wider triangle
        if min(slope, 180 - slope) > 5 or math.dist(middle, tip) < 2.4 * math.dist(*base):
            return False
    return True


def is_square(shape: Shape) -> bool:
    """The sign for a square section, as in □30."""
    lines = {tuple(sorted((s[i], s[i + 1]))) for s in shape for i in range(len(s) - 1) if s[i] != s[i + 1]}
    left, low, right, high = around(p for s in shape for p in s)
    wide, tall = right - left, high - low
    if not 0.4 < wide < 0.85 or abs(wide - tall) > 0.08 * wide or len(lines) != 4:
        return False
    near = 0.03
    sides = [
        any(all(abs(p[axis] - at) < near for p in line) and math.dist(*line) > 0.9 * wide for line in lines)
        for axis, at in ((0, left), (0, right), (1, low), (1, high))
    ]
    return all(sides)


def as_lines(shape: Shape) -> list[Line]:
    """The middle lines of a bar or a plus that is drawn as filled pieces, or nothing."""
    if any(len(s) < 4 or s[0] != s[-1] for s in shape):
        return []
    left, low, right, high = around(p for s in shape for p in s)
    wide, tall = right - left, high - low
    x, y = (left + right) / 2, (low + high) / 2
    if not wide or max(wide, tall) > 5 * min(wide, tall):
        flat = wide > tall
        return [((left, y), (right, y))] if flat else [((x, low), (x, high))]
    if tall < 0.25 * wide:
        return [((left, y), (right, y))]
    if abs(wide - tall) > 0.2 * wide:
        return []
    band = 0.15 * wide
    flat_part = [p for s in shape for p in s if abs(p[1] - y) < band]
    upright_part = [p for s in shape for p in s if abs(p[0] - x) < band]
    if any(abs(p[0] - x) >= band and abs(p[1] - y) >= band for s in shape for p in s):
        return []
    # A plus reaches all four sides, and its arms are no single corners
    reach = around(flat_part), around(upright_part)
    full = reach[0][2] - reach[0][0] > 0.95 * wide and reach[1][3] - reach[1][1] > 0.95 * tall
    return [((left, y), (right, y)), ((x, low), (x, high))] if full else []


def _corners(points: Sequence[Point]) -> tuple[Point, Point, Point] | None:
    """The corners of a triangle, open or closed."""
    found: list[Point] = []
    for p in points:
        if all(math.dist(p, q) > 0.02 for q in found):
            found.append(p)
    return (found[0], found[1], found[2]) if len(found) == 3 else None


def _off(point: Point, line: Line) -> float:
    """Distance from a point to a line that goes on at both ends."""
    (a, b), (c, d) = line
    return abs((c - a) * (point[1] - b) - (point[0] - a) * (d - b)) / math.dist(*line)
