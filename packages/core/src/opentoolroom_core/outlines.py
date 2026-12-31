# SPDX-License-Identifier: Apache-2.0
"""Finds text that a CAD program saved as filled shapes. A PDF reader sees no letters there.

The letters are not read, only reported. Otherwise a whole GD&T frame could be
missing without a word.
"""

import math
import statistics

from .characters import Character
from .geometry import Box, around
from .shapes import Stroke

REASON = "Text here is drawn as shapes, so it could not be read"
LARGEST = 30.0  # Points. Larger shapes are logos and parts
CORNERS = 7  # An arrow or a bar has fewer. Nearly every letter and digit has more
GAP = 1.2  # Letters, words and lines closer than this many letter heights go together
CELLS = 3  # The same between the cells of one frame
Shape = tuple[Box, bool]  # Whether it has as many corners as a letter


def find_outlined(strokes: list[Stroke], characters: list[Character], frame: Box) -> list[Box]:
    """Areas inside the drawing frame that hold letters drawn as shapes."""
    printed = [c.box for c in characters if c.text.strip()]
    letters: list[Shape] = []
    for stroke in strokes:
        if not stroke.filled or _is_quarter(stroke):
            continue
        box = stroke.box
        x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        if not 0.3 < _tall(box) < LARGEST or not (frame[0] < x < frame[2] and frame[1] < y < frame[3]):
            continue
        # Some files hold both: the shapes, and the same text on top so that it can be searched
        if any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in printed):
            continue
        letters.append((box, len(set(stroke.points)) >= CORNERS))
    groups = _together(letters, GAP)
    words = [m for m in groups if len(m) >= 3 and sum(is_detailed for _, is_detailed in m) >= 2]
    if not words:
        return []  # A few shapes alone are arrows, logos or symbols
    usual = statistics.median(_tall(box) for m in words for box, is_detailed in m if is_detailed)
    # On a sheet with such text, a single letter counts too. A hole seen at an angle is larger
    single = [m for m in groups if m not in words and any(is_detailed for _, is_detailed in m)]
    single = [m for m in single if all(_tall(box) < 3 * usual for box, _ in m)]
    areas = [(_around_all(m), True) for m in words + single]
    return sorted(_around_all(m) for m in _together(areas, 0, CELLS * usual))


def _is_quarter(stroke: Stroke) -> bool:
    """A black quarter of a circle. Two of them mark a hole or a centre, and are no letters."""
    left, top, right, bottom = stroke.box
    radius = right - left
    if len(stroke.points) < 5 or abs(bottom - top - radius) > 0.03 * radius:
        return False
    return any(
        all(d < 0.03 * radius or abs(d - radius) < 0.03 * radius for d in (math.dist(p, corner) for p in stroke.points))
        for corner in ((left, top), (left, bottom), (right, top), (right, bottom))
    )


def _tall(box: Box) -> float:
    return max(box[2] - box[0], box[3] - box[1])


def _around_all(members: list[Shape]) -> Box:
    return around(p for box, _ in members for p in ((box[0], box[1]), (box[2], box[3])))


def _together(shapes: list[Shape], gap: float, room: float = 0) -> list[list[Shape]]:
    """Shapes that stand close to each other, directly or through others.

    `gap` counts in heights of the larger shape, `room` in points.
    """
    waiting = sorted(shapes)
    groups = []
    while waiting:
        members = [waiting.pop()]
        for (left, top, right, bottom), _ in members:
            near: list[Shape] = []
            rest: list[Shape] = []
            for other in waiting:
                a, b, c, d = other[0]
                far = room + gap * max(right - left, bottom - top, c - a, d - b)
                close = a - right < far and left - c < far and b - bottom < far and top - d < far
                (near if close else rest).append(other)
            waiting = rest
            members += near
        groups.append(members)
    return groups
