# SPDX-License-Identifier: Apache-2.0
"""Recognises common signs that are drawn as lines instead of printed as text.

Only a shape that is certain counts. Any other small drawing beside text is kept
as an unread mark, so nobody takes the text without it for the whole callout.
"""

import math
from collections import defaultdict
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, replace

from .characters import UNREAD, Character
from .geometry import Box, Direction, Point, around, circle_of, slope_of, to_piece
from .line_work import Shape, as_lines, is_dimension_arrow, is_hole, is_square
from .shapes import Stroke


@dataclass(frozen=True, slots=True)
class Mark:
    """Small lines that touch each other."""

    strokes: tuple[Stroke, ...]
    box: Box
    alone: bool  # Touches no longer line, so it is not a piece of the part or an arrow


def strokes_near(characters: list[Character], strokes: list[Stroke], size: float) -> list[Stroke]:
    """The strokes that could matter for signs beside these characters. A page can hold thousands of others.

    The distance is so large that no mark beside a character is cut to the size of a sign.
    """
    step = 5 * size
    near = {(int(c.x // step) + i, int(c.y // step) + j) for c in characters for i in (-1, 0, 1) for j in (-1, 0, 1)}
    return [s for s in strokes if _extent(s.box) > 2 * size or any(cell in near for cell in _cells(s.box, step))]


def find_marks(strokes: list[Stroke], size: float) -> list[Mark]:
    """Sets of touching strokes that are no larger than a sign beside text of this size."""
    limit = 2 * size
    small = [s for s in strokes if _extent(s.box) <= limit]
    grid: dict[tuple[int, int], list[int]] = defaultdict(list)
    near = 0.04 * size
    for i, stroke in enumerate(small):
        a, b, c, d = stroke.box
        for cell in _cells((a - near, b - near, c + near, d + near), 0.5 * size):
            grid[cell].append(i)
    group = list(range(len(small)))

    def top(i: int) -> int:
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i

    for members in grid.values():
        together: list[list[int]] = []  # Strokes of one set need no look at each other, which saves most of the time
        for i in members:
            mine, others = [i], []
            for part in together:
                if top(i) == top(part[0]) or any(_touch(small[i], small[j], near) for j in part):
                    group[top(i)] = top(part[0])
                    mine += part
                else:
                    others.append(part)
            together = [*others, mine]
    sets: dict[int, list[Stroke]] = defaultdict(list)
    for i, stroke in enumerate(small):
        sets[top(i)].append(stroke)
    marks = []
    for members_ in sets.values():
        box = around(p for s in members_ for p in s.points)
        if 0.15 * size < _extent(box) <= limit:
            marks.append(Mark(tuple(members_), box, True))
    return _touching_long(marks, [s for s in strokes if _extent(s.box) > limit], limit, near)


def _touching_long(marks: list[Mark], long: list[Stroke], step: float, near: float) -> list[Mark]:
    grid: dict[tuple[int, int], list[tuple[Point, Point]]] = defaultdict(list)
    for stroke in long:
        for a, b in stroke.pieces:
            # Walk along the piece, so that a line across the page fills few cells
            count = int(math.dist(a, b) / step) + 1
            cells = {
                (int((a[0] + (b[0] - a[0]) * i / count) // step), int((a[1] + (b[1] - a[1]) * i / count) // step))
                for i in range(count + 1)
            }
            for cell in cells:
                grid[cell].append((a, b))
    result = []
    for mark in marks:
        x, y = int(mark.box[0] // step), int(mark.box[1] // step)
        around_it = [p for i in (-1, 0, 1, 2) for j in (-1, 0, 1, 2) for p in grid.get((x + i, y + j), [])]
        close = _reaching(around_it, mark.box, near)
        touches = bool(close) and any(
            _distance(s, p) <= near for t in mark.strokes for s in _reaching(t.pieces, mark.box, near) for p in close
        )
        result.append(replace(mark, alone=not touches))
    return result


def rings(strokes: list[Stroke], size: float) -> list[float]:
    """How wide each small circle is that could be a degree sign beside text of this size."""
    found = [s for s in strokes if len(s.points) >= 8 and 0.08 * size < _extent(s.box) < 0.5 * size]
    return [_extent(s.box) for s in found if circle_of(s.points)]


def read_signs(marks: list[Mark], characters: list[Character], holes: list[float]) -> list[Character]:
    """The marks that stand in a line of text, as signs or as unread characters.

    `holes` says how wide the small circles are that stand far from any text.
    """
    grid: dict[tuple[int, int], list[Character]] = defaultdict(list)
    step = 3 * max((c.size for c in characters), default=1)
    for c in characters:
        if c.text.strip():
            grid[int(c.x // step), int(c.y // step)].append(c)
    found = []
    parts: set[int] = set()
    # Some programs fill a ± piece by piece. Its two parts are then found by their middle lines
    lines = {id(m): _simple(m) for m in marks}
    for one, two in _pairs([m for m in marks if lines[id(m)]], lines, step / 3):
        # The bar of a ± does not touch the plus above it
        both = Mark(
            lines[id(one)] + lines[id(two)], around((*_ends(one.box), *_ends(two.box))), one.alone and two.alone
        )
        sign = _in_line(both, _beside(both, grid, step))
        if sign and sign.text == "±":
            found.append(sign)
            parts |= {id(one), id(two)}
    marks = [m for m in marks if id(m) not in parts]
    single = [(sign, m) for m in marks if (sign := _in_line(m, _beside(m, grid, step)))]
    single = _without_holes(single, marks, holes)
    found += _pair_brackets([(sign, m.alone) for sign, m in single])
    used = {id(m) for sign, m in single if sign.text not in ("(", ")", UNREAD)}
    # A sign may stand beside another sign, as in a counterbore before a diameter.
    for mark in marks:
        if id(mark) in used:
            continue  # Measured from itself it would be found a second time
        sign = _in_line(mark, found)
        if sign and sign.text not in ("(", ")", UNREAD):
            found.append(sign)
    return found


def _without_holes(
    single: list[tuple[Character, Mark]], marks: list[Mark], holes: list[float]
) -> list[tuple[Character, Mark]]:
    """A small ring is no degree sign when rings of the same size stand away from any text. They are holes."""
    beside = {id(m) for _, m in single}
    holes = holes + [_extent(m.box) for m in marks if id(m) not in beside and _is_ring(m)]
    return [
        (sign, m)
        for sign, m in single
        if sign.text != "°" or not any(abs(_extent(m.box) - wide) < 0.01 * wide for wide in holes)
    ]


def _is_ring(mark: Mark) -> bool:
    return len({s.points for s in mark.strokes}) == 1 and circle_of(mark.strokes[0].points) is not None


def _beside(mark: Mark, grid: dict[tuple[int, int], list[Character]], step: float) -> list[Character]:
    left, top, right, bottom = mark.box
    x, y = int((left + right) / 2 // step), int((top + bottom) / 2 // step)
    return [c for i in (-1, 0, 1) for j in (-1, 0, 1) for c in grid.get((x + i, y + j), [])]


def _simple(mark: Mark) -> tuple[Stroke, ...]:
    """One or two straight lines that show the same as the mark, or nothing."""
    if sum(len(s.points) - 1 for s in mark.strokes) <= 2:
        return mark.strokes
    return tuple(Stroke(line) for line in as_lines([s.points for s in mark.strokes]))


def _pairs(marks: list[Mark], lines: dict[int, tuple[Stroke, ...]], size: float) -> Iterator[tuple[Mark, Mark]]:
    """Marks of a few straight lines that are close enough to be one sign."""
    simple = sorted((m for m in marks if len(lines[id(m)]) <= 2), key=lambda m: m.box[0])
    for i, one in enumerate(simple):
        for two in simple[i + 1 :]:
            if two.box[0] > one.box[0] + size:
                break
            if _extent(around((*_ends(one.box), *_ends(two.box)))) <= 1.2 * size:
                yield one, two


def _ends(box: Box) -> tuple[Point, Point]:
    return (box[0], box[1]), (box[2], box[3])


def _in_line(mark: Mark, beside: list[Character]) -> Character | None:
    best: tuple[float, Character] | None = None
    for c in beside:
        way = Direction.of(c.angle)
        along, up = way.local((c.x, c.y))
        shape = [[_scale(way.local(p), along, up, c.size) for p in s.points] for s in mark.strokes]
        left, low, right, high = around(p for s in shape for p in s)
        gap = max(left - c.width / c.size, -right, 0)
        middle = (low + high) / 2
        if gap > 2 or not -0.1 <= middle <= 1 or low < -0.45 or high > 1.25 or right - left > 2:
            continue
        text = classify(shape)
        if right - left > 1.5 and text not in ("⌴", "⌵"):
            continue
        if gap > 1.2 and (text != "Ø" or right > 0):
            continue  # Only a diameter sign can stand further away, in front of a frame around its number
        if text == UNREAD and mark.alone and right <= 0 and gap < 0.6 and is_square(shape):
            text = "□"
        if text == UNREAD and (gap > 0.6 or not mark.alone or _is_line_work(shape, mark.box, beside)):
            continue
        if text == UNREAD and high - low < 0.1 and left > 0.5 * c.width / c.size:
            continue  # A dash behind a number is no minus. It is a piece of a centre line
        if text == "°" and left < 0:
            continue  # A small ring before a number is not a degree sign
        x, y = way.page((along + left * c.size, up))
        if best is None or gap < best[0]:
            best = gap, Character(text, x, y, c.angle, c.size, (right - left) * c.size, drawn=True)
    return best[1] if best else None


def _is_line_work(shape: Shape, box: Box, beside: list[Character]) -> bool:
    """True for lines that are certainly no sign: ticks, boxes around text and lines across text."""
    left, low, right, high = around(p for s in shape for p in s)
    if len({tuple(s) for s in shape}) == 1 and len(shape[0]) == 2:  # Some lines are drawn several times
        dash = high - low < 0.1 and 0.15 < (low + high) / 2 < 0.6  # It could be a drawn minus
        return not dash
    if is_hole(shape) or is_dimension_arrow(shape):
        return True
    if high - low < 0.35 and right - left < 0.35:
        return True
    for c in beside:
        a, b, d, e = c.box
        x, y = (a + d) / 2, (b + e) / 2
        if box[0] < x < box[2] and box[1] < y < box[3]:
            return True
    return False


def classify(shape: Shape) -> str:
    """The sign that a shape shows. Up is up, and 1 is the size of the text beside it."""
    left, low, right, high = around(p for s in shape for p in s)
    if len(shape) == 1 and (bracket := _bracket(shape[0])):
        return bracket
    lines = [(s[i], s[i + 1]) for s in shape if len(s) < 8 for i in range(len(s) - 1)]
    lines = [(a, b) for a, b in lines if math.dist(a, b) > 0.05]
    rounds = [r for s in shape if (r := circle_of(s))]
    curved = [s for s in shape if len(s) >= 8]
    if len(curved) == 1 and len(rounds) == 1:
        (cx, cy), radius = rounds[0]
        if not lines and radius < 0.25 and cy > 0.45:
            return "°"
        if len(lines) == 1 and 0.22 <= radius <= 0.6:
            a, b = lines[0]
            slope = slope_of(a, b)
            off = abs((b[0] - a[0]) * (a[1] - cy) - (a[0] - cx) * (b[1] - a[1])) / math.dist(a, b)
            reaches = min(math.dist(a, (cx, cy)), math.dist(b, (cx, cy))) > 0.9 * radius
            if off < 0.15 * radius and reaches and 40 <= slope <= 80 and math.dist(a, b) <= 4 * radius:
                return "Ø"
        return UNREAD
    if curved:
        return UNREAD
    flat = [p for p in lines if min(slope_of(*p), 180 - slope_of(*p)) < 5]
    upright = [p for p in lines if abs(slope_of(*p) - 90) < 5]
    sloping = [p for p in lines if p not in flat and p not in upright]
    wide, tall = right - left, high - low
    near = 0.08

    def level(p: tuple[Point, Point]) -> float:
        return (p[0][1] + p[1][1]) / 2

    def place(p: tuple[Point, Point]) -> float:
        return (p[0][0] + p[1][0]) / 2

    if len(flat) == 1 and len(upright) == 2 and not sloping:
        sides = sorted(map(place, upright))
        full = all(math.dist(*p) > 0.85 * tall for p in upright) and math.dist(*flat[0]) > 0.9 * wide
        if full and sides[0] - left < near and right - sides[1] < near and level(flat[0]) - low < near < tall:
            return "⌴"
    if len(flat) == 1 and len(upright) == 1 and len(sloping) == 2:
        stem = upright[0]
        tip = min(stem, key=lambda p: p[1])
        head = all(min(math.dist(tip, a), math.dist(tip, b)) < near for a, b in sloping)
        both = len({max(p, key=lambda q: q[1])[0] < tip[0] for p in sloping}) == 2
        if head and both and high - level(flat[0]) < near and abs(place(flat[0]) - place(stem)) < near:
            return "↧"
    if len(sloping) == 2 and not flat and not upright:
        # A V. The lines of a surface finish sign are steeper, and one is longer
        (a, b), (c, d) = ((min(p, key=lambda q: q[1]), max(p, key=lambda q: q[1])) for p in sloping)
        slopes = [min(slope_of(*p), 180 - slope_of(*p)) for p in sloping]
        even = abs(b[1] - d[1]) < near and abs(slopes[0] - slopes[1]) < 5
        if math.dist(a, c) < near and even and (b[0] - a[0]) * (d[0] - c[0]) < 0 and all(38 < s < 55 for s in slopes):
            return "⌵"
    if len(flat) == 2 and len(upright) == 1 and not sloping:
        lower, upper = sorted(flat, key=level)
        stem = upright[0]
        crosses = abs(level(upper) - (stem[0][1] + stem[1][1]) / 2) < near and abs(place(upper) - place(stem)) < near
        alike = abs(math.dist(*lower) - math.dist(*upper)) < 0.15 and abs(place(lower) - place(upper)) < near
        if crosses and alike and level(lower) - low < near and level(lower) <= min(p[1] for p in stem) + near:
            return "±"
    return UNREAD


def _bracket(points: Sequence[Point]) -> str:
    """A tall, flat arc. Only a pair around a text counts, see _pair_brackets."""
    left, low, right, high = around(points)
    if len(points) < 5 or not 0.8 < high - low < 1.7 or not 0.05 < right - left < 0.45:
        return ""
    first, last = points[0], points[-1]
    middle = min(points, key=lambda p: abs(p[1] - (low + high) / 2))
    ends = abs(first[1] - last[1]) > 0.95 * (high - low) and abs(first[0] - last[0]) < 0.2 * (right - left)
    if not ends or abs(middle[0] - first[0]) < 0.9 * (right - left):
        return ""
    return "(" if middle[0] < first[0] else ")"


def _pair_brackets(signs: list[tuple[Character, bool]]) -> list[Character]:
    """Keeps ( and ) that belong to each other. One alone is an arc of the part, or an unread sign."""
    found = [s for s, _ in signs if s.text not in "()"]
    brackets = [(s, alone) for s, alone in signs if s.text in "()"]
    for s, alone in brackets:
        way = Direction.of(s.angle)
        along, up = way.local((s.x, s.y))
        paired = False
        for other, _ in brackets:
            there, level = way.local((other.x, other.y))
            gap = (there - along) / s.size * (1 if s.text == "(" else -1)
            fits = other.angle == s.angle and abs(level - up) < 0.1 * s.size and 0.5 < gap < 8
            paired = paired or (fits and other.text != s.text)
        if paired:
            found.append(s)
        elif alone:
            found.append(replace(s, text=UNREAD))
    return found


def _scale(point: Point, along: float, up: float, size: float) -> Point:
    return (point[0] - along) / size, (point[1] - up) / size


def _extent(box: Box) -> float:
    return max(box[2] - box[0], box[3] - box[1])


def _cells(box: Box, step: float) -> list[tuple[int, int]]:
    xs = range(int(box[0] // step), int(box[2] // step) + 1)
    return [(x, y) for x in xs for y in range(int(box[1] // step), int(box[3] // step) + 1)]


def _touch(a: Stroke, b: Stroke, near: float) -> bool:
    p, q = a.box, b.box
    if p[0] > q[2] + near or q[0] > p[2] + near or p[1] > q[3] + near or q[1] > p[3] + near:
        return False
    others = _reaching(b.pieces, p, near)
    return bool(others) and any(_distance(s, t) <= near for s in _reaching(a.pieces, q, near) for t in others)


def _reaching(pieces: Iterable[tuple[Point, Point]], box: Box, near: float) -> list[tuple[Point, Point]]:
    """Only the pieces that come near a box. Shaded views have hundreds of thousands."""
    left, top, right, bottom = box[0] - near, box[1] - near, box[2] + near, box[3] + near
    return [
        (a, b)
        for a, b in pieces
        if (a[0] >= left or b[0] >= left)
        and (a[0] <= right or b[0] <= right)
        and (a[1] >= top or b[1] >= top)
        and (a[1] <= bottom or b[1] <= bottom)
    ]


def _distance(s: tuple[Point, Point], t: tuple[Point, Point]) -> float:
    """Distance between two straight pieces. Zero when they cross."""

    def side(a: Point, b: Point, c: Point) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    if side(*s, t[0]) * side(*s, t[1]) < 0 and side(*t, s[0]) * side(*t, s[1]) < 0:
        return 0
    return min(to_piece(t[0], *s), to_piece(t[1], *s), to_piece(s[0], *t), to_piece(s[1], *t))
