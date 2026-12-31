# SPDX-License-Identifier: Apache-2.0
"""What the lines around a text say about it: a size, a surface finish or only a name."""

import math
import re

from .geometry import Point, circle_of, to_piece
from .runs import Group
from .shapes import Stroke

Piece = tuple[Point, Point]


class Surroundings:
    """All lines of a page, quick to search around one text."""

    STEP = 40.0  # Points

    def __init__(self, strokes: list[Stroke]) -> None:
        self.grid: dict[tuple[int, int], list[tuple[Piece, Stroke]]] = {}
        for stroke in strokes:
            for a, b in stroke.pieces:
                count = int(math.dist(a, b) / self.STEP) + 1
                steps = [(a[0] + (b[0] - a[0]) * i / count, a[1] + (b[1] - a[1]) * i / count) for i in range(count + 1)]
                cells = {(int(x // self.STEP), int(y // self.STEP)) for x, y in steps}
                for cell in cells:
                    self.grid.setdefault(cell, []).append(((a, b), stroke))

    def near(self, group: Group) -> list[tuple[Piece, Stroke]]:
        """Lines around the text, in its own direction. The baseline starts at 0, 0 and 1 is the text size."""
        left, top, right, bottom = group.box
        room = 2 * group.size
        found = []
        for x in range(int((left - room) // self.STEP), int((right + room) // self.STEP) + 1):
            for y in range(int((top - room) // self.STEP), int((bottom + room) // self.STEP) + 1):
                for (a, b), stroke in self.grid.get((x, y), []):
                    found.append(((self._local(group, a), self._local(group, b)), stroke))
        return found

    @staticmethod
    def _local(group: Group, point: Point) -> Point:
        along, up = group.way.local(point)
        return (along - group.left) / group.size, (up - group.baseline) / group.size


def has_dimension_line(group: Group, near: list[tuple[Piece, Stroke]]) -> bool:
    """A line along the text, under it, over it or at its ends. A name beside a hole has none."""
    wide = (group.right - group.left) / group.size
    middle = wide / 2, 0.36
    ends = []  # Lines that stop at the text and point at its middle, because the text stands in their gap
    for (a, b), _ in near:
        if math.dist(a, b) > 0.5 and (side := _points_at(a, b, middle, wide)):
            ends.append(side)
        if abs(a[1] - b[1]) > 0.06 * abs(a[0] - b[0]) or abs(a[0] - b[0]) < 0.3:
            continue
        first, last = min(a[0], b[0]), max(a[0], b[0])
        level = (a[1] + b[1]) / 2
        along = min(last, wide) - max(first, 0)
        if (-1.3 < level < 0 or 0.7 < level < 1.6) and along > 0.5 * min(wide, 1):
            return True
        if -0.3 < level < 1 and (-1.5 < last <= 0.2 or wide - 0.2 <= first < wide + 1.5) and last - first > 0.5:
            return True
    if len({side > 0 for side in ends}) == 2:
        return True
    # One line alone could also be a centre line that ends beside a name such as 1
    return bool(ends) and re.fullmatch(r"\d{1,2}", group.text.strip()) is None


def _points_at(a: Point, b: Point, middle: Point, wide: float) -> float:
    """1 or -1 when a line ends just over or under the text and points at its middle, else 0."""
    near, far = sorted((a, b), key=lambda p: math.dist(p, middle))
    if not -0.2 <= near[0] <= wide + 0.2 or not (-1 < near[1] <= 0 or 0.72 <= near[1] < 1.72):
        return 0
    x, y = near[0] - far[0], near[1] - far[1]
    if abs(y) < abs(x) or (near[1] > middle[1]) == (y > 0):
        return 0  # Along the text, or away from it
    at = near[0] + x * (middle[1] - near[1]) / y
    return math.copysign(1, near[1] - middle[1]) if abs(at - middle[0]) < 0.2 else 0


def in_finish_sign(group: Group, near: list[tuple[Piece, Stroke]]) -> bool:
    """The two sloping lines of a surface finish sign meet in a point under the number, or over it when it is turned."""
    wide = (group.right - group.left) / group.size
    falling, rising, under_left, under_right = [], [], [], []
    for (a, b), _ in near:
        slope = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180
        low = min(a, b, key=lambda p: p[1])
        if -3 < low[1] < -0.4 and -1.5 < low[0] < wide + 1 and math.dist(a, b) > 0.5:
            if 52 < slope < 68:
                rising.append(low)
            elif 112 < slope < 128:
                falling.append(low)
        high = max(a, b, key=lambda p: p[1])
        if 1.2 < high[1] < 3 and -0.5 < high[0] < wide + 0.5 and math.dist(a, b) > 0.5:
            if 52 < slope < 68:
                under_left.append(high)
            elif 112 < slope < 128:
                under_right.append(high)
    under = any(math.dist(p, q) < 0.15 for p in falling for q in rising)
    return under or any(math.dist(p, q) < 0.15 for p in under_left for q in under_right)


def in_round_frame(group: Group, near: list[tuple[Piece, Stroke]]) -> bool:
    """A frame with straight sides along the text and round ends: a size that must be inspected."""
    outline = _outline(group, near)
    if len(outline) < 12:
        return False
    xs, ys = ([p[axis] for _, p, _ in outline] for axis in (0, 1))
    level = [abs(a[1] - b[1]) < 0.02 * math.dist(a, b) and math.dist(a, b) > 0.4 for _, _, (a, b) in outline]
    sides = {p[1] > 0.36 for flat, (_, p, _) in zip(level, outline, strict=True) if flat}
    # The rays that end at the two ends of a box meet upright lines
    ends = [(a, b) for flat, (_, _, (a, b)) in zip(level, outline, strict=True) if not flat]
    bent = sum(abs(a[0] - b[0]) > 0.1 * math.dist(a, b) for a, b in ends)
    return len(sides) == 2 and bent >= 4 and max(xs) - min(xs) > 1.4 * (max(ys) - min(ys))


def in_balloon(group: Group, near: list[tuple[Piece, Stroke]]) -> bool:
    """A circle, triangle or hexagon close around the text: an item number, not a size.

    The outline can be one line or several.
    """
    outline = _outline(group, near)
    if len(outline) < 12:
        return False
    distances = [d for d, _, _ in outline]
    sloping = sum(min(abs(a[0] - b[0]), abs(a[1] - b[1])) > 0.1 * math.dist(a, b) for _, _, (a, b) in outline)
    return sloping >= 6 and max(distances) < 2 * min(distances) and min(distances) > 0.45


def _outline(group: Group, near: list[tuple[Piece, Stroke]]) -> list[tuple[float, Point, Piece]]:
    """What stands around the middle of a text in 12 directions: how far, where, and which line."""
    x, y = (group.right - group.left) / group.size / 2, 0.36
    short = [p for p, _ in near if 0.05 < math.dist(*p) < 2.5]
    found = []
    for turn in range(15, 375, 30):
        way = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        hits = [(d, p) for p in short if (d := _hit((x, y), way, p)) is not None and d < 2.2]
        if not hits:
            continue
        distance, piece = min(hits)
        found.append((distance, (x + distance * way[0], y + distance * way[1]), piece))
    return found


def _hit(start: Point, way: Point, piece: Piece) -> float | None:
    """How far a ray goes before it meets a piece."""
    (a, b), (c, d) = piece
    x, y = c - a, d - b
    across = way[0] * y - way[1] * x
    if abs(across) < 1e-9:
        return None
    s, t = a - start[0], b - start[1]
    along = (s * y - t * x) / across
    place = (s * way[1] - t * way[0]) / across
    return along if along > 0 and -0.02 <= place <= 1.02 else None


def ring_behind(group: Group, near: list[tuple[Piece, Stroke]]) -> bool:
    """A small circle where a degree sign would stand."""
    wide = (group.right - group.left) / group.size
    for stroke in {id(s): s for _, s in near}.values():
        points = [Surroundings._local(group, p) for p in stroke.points]
        if (ring := circle_of(points)) and 0.04 < ring[1] < 0.25:
            (x, y), radius = ring
            if not (-0.2 < x - radius - wide < 1.2 and 0.45 < y < 1.1):
                continue
            # A line across the ring is the centre line of a hole
            if not any(to_piece((x, y), *piece) < 0.5 * radius for piece, other in near if other is not stroke):
                return True
    return False
