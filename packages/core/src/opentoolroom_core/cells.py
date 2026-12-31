# SPDX-License-Identifier: Apache-2.0
"""Finds the ruled cell around a piece of text: a frame, a box or a table field."""

import bisect
from collections.abc import Iterable
from dataclasses import dataclass

from .geometry import Direction
from .shapes import Stroke

Rule = tuple[float, float, float]  # Where the line stands, where it starts, where it ends


@dataclass(frozen=True, slots=True)
class Cell:
    left: float
    low: float
    right: float
    high: float


@dataclass(frozen=True, slots=True)
class Ruling:
    """All straight lines along the text and across it, sorted by where they stand."""

    flat: list[Rule]
    upright: list[Rule]

    @classmethod
    def of(cls, strokes: Iterable[Stroke], way: Direction) -> "Ruling":
        flat, upright = [], []
        for stroke in strokes:
            for a, b in stroke.pieces:
                (x, y), (s, t) = way.local(a), way.local(b)
                wide, tall = abs(x - s), abs(y - t)
                if max(wide, tall) < 2:
                    continue  # Points. Shorter than any side of a cell
                if tall < 0.02 * wide:
                    flat.append(((y + t) / 2, min(x, s), max(x, s)))
                elif wide < 0.02 * tall:
                    upright.append(((x + s) / 2, min(y, t), max(y, t)))
        return cls(_whole(flat), _whole(upright))


def _whole(rules: list[Rule]) -> list[Rule]:
    """Joins pieces that lie on one line and touch. CAD programs draw one side in several pieces."""
    joined: list[Rule] = []
    level: list[Rule] = []

    def close() -> None:
        start = len(joined)
        for at, first, last in sorted(level, key=lambda r: r[1]):
            if len(joined) > start and first <= joined[-1][2] + 0.2:
                joined[-1] = joined[-1][0], joined[-1][1], max(joined[-1][2], last)
            else:
                joined.append((at, first, last))

    for rule in sorted(rules):
        if level and rule[0] - level[0][0] > 0.2:
            close()
            level = []
        level.append(rule)
    close()
    return sorted(joined)


def find_cell(ruling: Ruling, left: float, low: float, right: float, high: float, size: float) -> Cell | None:
    """The cell that holds this text, if lines close all four sides."""
    centre = (left + right) / 2
    slack = 0.3 * size  # Glyph boxes are a little larger than the ink
    room = 1.2 * size
    tall = 2.6 * size  # A datum cell can be as high as two rows
    under = _nearest(ruling.flat, low + slack, low - tall, centre, centre)
    over = _nearest(ruling.flat, high - slack, high + tall, centre, centre)
    if under is None or over is None:
        return None
    # A side must reach both. A centre line that only crosses the frame does not
    side = under[0] + 0.15 * size, over[0] - 0.15 * size
    one = _nearest(ruling.upright, left + slack, left - room, *side)
    two = _nearest(ruling.upright, right - slack, right + room, *side)
    if one is None or two is None:
        return None
    near = 0.15 * size
    closed = all(s <= one[0] + near and e >= two[0] - near for _, s, e in (under, over))
    return Cell(one[0], under[0], two[0], over[0]) if closed else None


def cell_before(ruling: Ruling, cell: Cell, size: float) -> Cell | None:
    """The cell to the left in the same row. A drawn sign inside must not be taken for one of its sides."""
    near = 0.15 * size
    reaching = [
        at
        for at, first, last in ruling.upright
        if cell.left - 3.5 * size < at < cell.left - 0.6 * size
        and first <= cell.low + near
        and last >= cell.high - near
    ]
    if not reaching:
        return None
    left = max(reaching)
    closed = all(
        any(
            abs(at - side) < 0.3 and first <= left + near and last >= cell.left - near
            for at, first, last in ruling.flat
        )
        for side in (cell.low, cell.high)
    )
    return Cell(left, cell.low, cell.left, cell.high) if closed else None


def box_sides(ruling: Ruling, cell: Cell, size: float) -> int:
    """How many sides of a cell end at its corners. A real box has four.

    Extension lines can cross around a number and close it in too, but they run on.
    """
    count = 0
    for rules, places, start, end in (
        (ruling.flat, (cell.low, cell.high), cell.left, cell.right),
        (ruling.upright, (cell.left, cell.right), cell.low, cell.high),
    ):
        for place in places:
            count += any(
                abs(at - place) < 0.3 and abs(first - start) < 0.2 * size and abs(last - end) < 0.2 * size
                for at, first, last in rules
            )
    return count


def _nearest(rules: list[Rule], start: float, stop: float, first: float, last: float) -> Rule | None:
    """The first line on the way from start to stop that passes the text."""
    lower, upper = min(start, stop), max(start, stop)
    found = rules[bisect.bisect_left(rules, (lower,)) : bisect.bisect_right(rules, (upper, float("inf")))]
    for rule in found if stop > start else reversed(found):
        if rule[1] <= first and rule[2] >= last:
            return rule
    return None
