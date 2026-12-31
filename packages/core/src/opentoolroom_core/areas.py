# SPDX-License-Identifier: Apache-2.0
"""Which part of the sheet a text stands in: border, table, title block or the views.

Numbers in the first three are never sizes of the part.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from .cells import Ruling
from .characters import Character
from .geometry import Box, Direction
from .labels import label_of
from .parse import parse
from .runs import Group, make
from .shapes import Stroke

Lines = list[tuple[float, float, float]]

FRAME_SIGNS = "⏤⏥○⌭⌒⌓∠⏊∥⌖◎⌯↗⌰\ufffd"  # What the first cell of a GD&T frame holds
ZONE = re.compile(r"[A-Za-z]{1,2}|\d{1,2}")  # The names along the border of a sheet
TITLE_FIELDS = 2  # A table with this many title block labels is the title block
OPEN_TITLE_FIELDS = 3  # The same for one box without lines between its fields


@dataclass(frozen=True, slots=True)
class Field:
    """One ruled field of a table."""

    box: Box


@dataclass(slots=True)
class Table:
    fields: list[Field]
    texts: dict[Field, list[Group]] = field(default_factory=dict)
    loose: list[Group] = field(default_factory=list)  # Inside the table, but in no single field

    @property
    def box(self) -> Box:
        boxes = [f.box for f in self.fields]
        return (
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        )


@dataclass(slots=True)
class Areas:
    frame: Box
    border: list[Group]
    doubtful: list[Group]  # Numbers outside the frame that do not count like zones
    title_blocks: list[Table]
    other_tables: list[Table]  # Known by their labels, such as a revision table
    unknown_tables: list[Table]
    views: list[Group]


def split_at_rules(groups: list[Group], strokes: list[Stroke], width: float, height: float) -> list[Group]:
    """Parts a text that runs over the line between two fields, such as a revision and a date."""
    ruling = Ruling.of(strokes, Direction.of(0))
    flat = [(-at, first, last) for at, first, last in ruling.flat]
    upright = [(at, -last, -first) for at, first, last in ruling.upright]
    result = []
    for g in groups:
        left, top, right, bottom = g.box
        slack = 0.3 * g.size
        crossing = [at for at, a, b in upright if left < at < right and a <= top + slack and b >= bottom - slack]
        parts = [g]
        whole = g.cell or g.text.strip()[:1] in FRAME_SIGNS or parse(g.text)  # A callout is never cut
        if crossing and g.angle == 0 and not whole:
            pieces = _parts(g, crossing)
            fields = [_field(flat, upright, piece, 0.06 * width * height) for piece in pieces]
            if all(fields) and len(set(fields)) == len(pieces):
                parts = pieces
        result += parts
    return result


def _parts(g: Group, crossing: list[float]) -> list[Group]:
    ink = [c for c in sorted(g.characters, key=lambda c: c.x) if c.text.strip()]
    parts = [[ink[0]]]
    for last, c in zip(ink, ink[1:], strict=False):
        # The line must stand in a gap, not run through a letter
        if any(last.x + last.width - 0.2 * g.size <= at <= c.x + 0.2 * g.size for at in crossing):
            parts.append([])
        parts[-1].append(c)
    return [_same_spaces(g, part) for part in parts] if len(parts) > 1 else [g]


def _same_spaces(g: Group, part: list[Character]) -> Group:
    first, last = part[0].x, part[-1].x
    return make([c for c in sorted(g.characters, key=lambda c: c.x) if first <= c.x <= last])


def split_areas(groups: list[Group], strokes: list[Stroke], width: float, height: float) -> Areas:
    ruling = Ruling.of(strokes, Direction.of(0))
    # Page positions from here on: down is positive
    flat = [(-at, first, last) for at, first, last in ruling.flat]
    upright = [(at, -last, -first) for at, first, last in ruling.upright]
    frame = _frame(flat, upright, groups, width, height)
    # Only names of zones are left out. Longer text outside the frame is treated like any other
    outer = [g for g in groups if not _holds(frame, _middle(g))]
    inner = [g for g in groups if _holds(frame, _middle(g))]
    border = _zones(outer) + _zone_row(inner, height) + _zone_column(inner, width)
    zones = {id(g) for g in border}
    doubtful = [g for g in outer if id(g) not in zones and ZONE.fullmatch(g.text.strip())]
    outside = {id(g) for g in border + doubtful}
    rest = [g for g in groups if id(g) not in outside]
    largest = 0.06 * width * height
    fields: dict[Box, Field] = {}
    texts: dict[Field, list[Group]] = {}
    for g in rest:
        box = _field(flat, upright, g, largest)
        if box:
            box = _outer(flat, upright, box)
            place = fields.setdefault(box, Field(box))
            texts.setdefault(place, []).append(g)
    _into_first_field(texts)
    areas = Areas(frame, border, doubtful, [], [], [], [])
    taken: set[int] = set()
    for members in _touching(list(texts)):
        table = Table(members, {f: texts[f] for f in members})
        named = [n[0] for f in members for g in table.texts[f] if (n := label_of(g.text))]
        frames = any(g.text[:1] in FRAME_SIGNS for f in members for g in table.texts[f])
        titles = len({*named} - {"other"})
        ruled = len(members) >= 3 and titles >= TITLE_FIELDS
        if _is_parts_list(table):
            areas.unknown_tables.append(table)
        elif (ruled or titles >= OPEN_TITLE_FIELDS) and not re.search(r"REVISION HISTORY|REVISIONS\b", _text(table)):
            areas.title_blocks.append(table)
        elif len(named) >= 2 and len(members) >= 3:
            areas.other_tables.append(table)
        elif len(members) >= 6 and not frames and _is_grid(members):
            areas.unknown_tables.append(table)
        elif not frames and not titles and _is_row(members, table):
            areas.unknown_tables.append(table)
        else:
            continue
        taken |= {id(g) for f in members for g in table.texts[f]}
    # Text without its own field, such as a second line that crosses a rule
    for table in areas.title_blocks + areas.other_tables + areas.unknown_tables:
        for g in rest:
            if id(g) not in taken and _holds(table.box, _middle(g)):
                table.loose.append(g)
                taken.add(id(g))
    areas.views = [g for g in rest if id(g) not in taken]
    return areas


def _zones(outside: list[Group]) -> list[Group]:
    """The names of zones among the texts outside the frame. Their numbers count 1, 2, 3 without a gap."""
    names = [g for g in outside if ZONE.fullmatch(g.text.strip())]
    numbers = {int(g.text) for g in names if g.text.strip().isdecimal()}
    if numbers != set(range(1, len(numbers) + 1)):
        names = [g for g in names if not g.text.strip().isdecimal()]
    return names


def _zone_row(inside: list[Group], height: float) -> list[Group]:
    """Zone numbers at the edge of the sheet, when the frame beside them is broken or covered by other text."""
    numbers = [g for g in inside if re.fullmatch(r"\d{1,2}", g.text.strip()) and g.angle == 0]
    found = []
    # A longer row is a surer sign, so it may stand further in
    for edge, band, least in ((True, 0.05, 3), (False, 0.05, 3), (True, 0.1, 4), (False, 0.1, 4)):
        row = [g for g in numbers if (g.box[3] < band * height if edge else g.box[1] > (1 - band) * height)]
        for first in row:
            line = [g for g in row if abs(g.baseline - first.baseline) < 0.1 * g.size]
            count = [int(g.text) for g in sorted(line, key=lambda g: g.left)]
            if (
                len(count) >= least
                and sorted(count) == list(range(1, len(count) + 1))
                and count in (sorted(count), sorted(count)[::-1])
            ):
                found += [g for g in line if g not in found]
                break
    return found


def _zone_column(inside: list[Group], width: float) -> list[Group]:
    """The same for the letters at the sides. Between two frames they look like fields of a table."""
    letters = [g for g in inside if re.fullmatch(r"[A-Z]", g.text.strip()) and g.angle == 0 and not g.boxed]
    found = []
    for edge in (True, False):
        side = [g for g in letters if (g.box[2] < 0.1 * width if edge else g.box[0] > 0.9 * width)]
        for first in side:
            line = [g for g in side if abs(_middle(g)[0] - _middle(first)[0]) < 0.5 * g.size]
            names = "".join(g.text.strip() for g in sorted(line, key=lambda g: g.box[1]))
            alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[: len(names)]
            if len(names) >= 4 and names in (alphabet, alphabet[::-1]):
                found += line
                break
    return found


def _frame(flat: Lines, upright: Lines, groups: list[Group], width: float, height: float) -> Box:
    """The drawing frame, or the whole page when none is drawn.

    A second frame further in counts only when nothing but zone names stands
    between the two. A long line in the title block must not become the frame.
    """
    edge = 3
    places = [(_middle(g), ZONE.fullmatch(g.text.strip()) is not None) for g in groups]
    sizes = [_middle(g) for g in groups if not ZONE.fullmatch(g.text.strip()) and parse(g.text.strip())]

    def side(lines: Lines, length: float, across: float, axis: int, from_start: bool) -> float:
        end = 0.0 if from_start else length
        found = [(abs(at - end), at, b - a) for at, a, b in lines if edge < abs(at - end) < 0.15 * length]
        chosen = None
        for _, at, long in sorted(found):
            if any(p[axis] < at if from_start else p[axis] > at for p in sizes):
                break  # Sizes stand outside this line, so it is a line of the part or a view
            if chosen is None:
                chosen = at if long > 0.6 * across else None
            elif long > 0.85 * across:
                outer, inner = min(chosen, at), max(chosen, at)
                if all(is_short for p, is_short in places if outer < p[axis] < inner):
                    chosen = at
        return end if chosen is None else chosen

    return (
        side(upright, width, height, 0, True),
        side(flat, height, width, 1, True),
        side(upright, width, height, 0, False),
        side(flat, height, width, 1, False),
    )


def _field(flat: Lines, upright: Lines, g: Group, largest: float) -> Box | None:
    """The smallest ruled field around a text, if lines close it."""
    left, top, right, bottom = g.box
    x, y = _middle(g)
    slack = 0.3 * g.size
    tops = [at for at, a, b in flat if at <= top + slack and a <= x <= b]
    bottoms = [at for at, a, b in flat if at >= bottom - slack and a <= x <= b]
    lefts = [at for at, a, b in upright if at <= left + slack and a <= y <= b]
    rights = [at for at, a, b in upright if at >= right - slack and a <= y <= b]
    if not (tops and bottoms and lefts and rights):
        return None
    box = max(lefts), max(tops), min(rights), min(bottoms)
    if (box[2] - box[0]) * (box[3] - box[1]) > largest:
        return None
    near = 2.2
    closed = (
        any(abs(at - box[i]) < near and a <= box[0] + near and b >= box[2] - near for at, a, b in flat) for i in (1, 3)
    )
    sides = (
        any(abs(at - box[i]) < near and a <= box[1] + near and b >= box[3] - near for at, a, b in upright)
        for i in (0, 2)
    )
    return (round(box[0], 1), round(box[1], 1), round(box[2], 1), round(box[3], 1)) if all((*closed, *sides)) else None


def _outer(flat: Lines, upright: Lines, box: Box) -> Box:
    """The field itself, when a frame for the text stands just inside its lines."""
    inside = 4.5
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    left = [at for at, a, b in upright if box[0] - inside < at < box[0] - 0.3 and a <= y <= b]
    top = [at for at, a, b in flat if box[1] - inside < at < box[1] - 0.3 and a <= x <= b]
    right = [at for at, a, b in upright if box[2] + 0.3 < at < box[2] + inside and a <= y <= b]
    bottom = [at for at, a, b in flat if box[3] + 0.3 < at < box[3] + inside and a <= x <= b]
    if not (left and top and right and bottom):
        return box
    return round(max(left), 1), round(max(top), 1), round(min(right), 1), round(min(bottom), 1)


def _touching(fields: list[Field]) -> Iterable[list[Field]]:
    """Fields that share a side, directly or through others."""
    open_fields = list(fields)
    while open_fields:
        members = [open_fields.pop()]
        for one in members:
            for other in [f for f in open_fields if _side_by_side(one.box, f.box)]:
                open_fields.remove(other)
                members.append(other)
        yield members


def _side_by_side(a: Box, b: Box) -> bool:
    near = 2
    across = min(a[2], b[2]) - max(a[0], b[0])
    down = min(a[3], b[3]) - max(a[1], b[1])
    return across > -near and down > -near and (across > near or down > near)


def _is_grid(fields: list[Field]) -> bool:
    return len({f.box[0] for f in fields}) >= 2 and len({f.box[1] for f in fields}) >= 3


def _into_first_field(texts: dict[Field, list[Group]]) -> None:
    """A long text can run over the end of its field. It belongs to the field where it starts."""
    for wide in list(texts):
        for g in list(texts[wide]):
            start = g.box[0] + 0.2 * g.size, (g.box[1] + g.box[3]) / 2
            for small in texts:
                a, b = small.box, wide.box
                inside = a != b and a[0] >= b[0] - 1 and a[1] >= b[1] - 1 and a[2] <= b[2] + 1 and a[3] <= b[3] + 1
                if inside and _holds(a, start):
                    texts[wide].remove(g)
                    texts[small].append(g)
                    break
    for place in [f for f, members in texts.items() if not members]:
        del texts[place]


def _is_parts_list(table: Table) -> bool:
    text = _text(table)
    heads = re.search(r"\bITEM\b|\bPOS\b", text) and re.search(r"\bQTY\b|\bQUANTITY\b", text)
    return bool(re.search(r"PARTS LIST|BILL OF MATERIAL|STÜCKLISTE", text) or heads)


def _is_row(fields: list[Field], table: Table) -> bool:
    """A small table: a row of three fields or more, and one of them holds a word such as Hole."""
    for one in fields:
        row = [f for f in fields if abs(f.box[1] - one.box[1]) < 1 and abs(f.box[3] - one.box[3]) < 1]
        words = [g for f in row for g in table.texts[f] if re.fullmatch(r"[^\W\d_]{4,}", g.text.strip())]
        if len(row) >= 3 and words:
            return True
    return False


def _text(table: Table) -> str:
    return " ".join(g.text for members in table.texts.values() for g in members).upper()


def _middle(g: Group) -> tuple[float, float]:
    left, top, right, bottom = g.box
    return (left + right) / 2, (top + bottom) / 2


def _holds(box: Box, point: tuple[float, float]) -> bool:
    return box[0] <= point[0] <= box[2] and box[1] <= point[1] <= box[3]
