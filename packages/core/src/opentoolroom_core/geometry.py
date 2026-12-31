# SPDX-License-Identifier: Apache-2.0
"""Places on a page, and the same places seen along a line of text.

Page positions are in points from the top left, after rotation. An angle is the
reading direction, clockwise in degrees: 0 reads to the right, 270 reads upwards.
"""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

Point = tuple[float, float]
Box = tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class Direction:
    """Turns page positions into (along, up) positions for text at one angle."""

    cos: float
    sin: float

    @classmethod
    def of(cls, angle: float) -> "Direction":
        return cls(math.cos(math.radians(angle)), math.sin(math.radians(angle)))

    def local(self, point: Point) -> Point:
        x, y = point
        return x * self.cos + y * self.sin, x * self.sin - y * self.cos

    def page(self, point: Point) -> Point:
        along, up = point
        return along * self.cos + up * self.sin, along * self.sin - up * self.cos


def around(points: Iterable[Point]) -> Box:
    """The smallest upright box that holds all points."""
    xs, ys = zip(*points, strict=True)
    return min(xs), min(ys), max(xs), max(ys)


def turned(a: float, b: float) -> float:
    """How far two angles are apart, from 0 to 180."""
    return abs((a - b + 180) % 360 - 180)


def circle_of(points: Sequence[Point]) -> tuple[Point, float] | None:
    left, low, right, high = around(points)
    radius = (right - left + high - low) / 4
    if len(points) < 8 or not radius or math.dist(points[0], points[-1]) > 0.35 * radius:
        return None
    centre = (left + right) / 2, (low + high) / 2
    return (centre, radius) if all(abs(math.dist(p, centre) - radius) < 0.1 * radius for p in points) else None


def slope_of(a: Point, b: Point) -> float:
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180


def to_piece(p: Point, a: Point, b: Point) -> float:
    """Distance from a point to a straight piece."""
    x, y = b[0] - a[0], b[1] - a[1]
    length = x * x + y * y
    t = max(0.0, min(1.0, ((p[0] - a[0]) * x + (p[1] - a[1]) * y) / length)) if length else 0.0
    return math.dist(p, (a[0] + t * x, a[1] + t * y))
