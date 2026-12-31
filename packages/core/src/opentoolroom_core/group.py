# SPDX-License-Identifier: Apache-2.0
"""Joins loose characters into callouts.

The order matters: characters into runs along their own reading direction, runs
into sizes with their tolerances, lines into hole callouts, cells into frames.
"""

import re
import statistics
from collections import defaultdict
from decimal import Decimal
from functools import partial

from .cells import Cell, Ruling, box_sides, cell_before, find_cell
from .characters import NUMBER, UNREAD, Character
from .fractions import join_fractions
from .frame_signs import frame_sign
from .geometry import around, turned
from .line_parts import join_counts, join_ends, part_ends, part_signs
from .runs import Group, join_characters, make, merge, take
from .shapes import Stroke
from .signs import find_marks, read_signs, rings, strokes_near

GEOMETRY_SIGNS = "⏤⏥○⌭⌒⌓∠⏊∥⌖◎⌯↗⌰"
TOLERANCE = re.compile(rf"[+±-]\s*{NUMBER}°?|0+([.,]0+)?°?|[.,]0+")
SIGNED = re.compile(r"[+±-]\s*[.,]?\d")
TAKES_TOLERANCE = re.compile(r"\d°?\s*[(]?$|\bTHRU(\s+ALL)?\s*$|\d\s?[A-Za-z]{1,2}\d{1,2}$")
_SINK = r"(?i:c'?s[iu]nk|csk|counter\s?s[iu]nk)"
CONTINUES = re.compile(
    rf"\s*((?:(?i:BACK|REAR|REVERSE)(?:\s*(?i:SIDE))?\s*)?(?:\d+\s*[-xX×]\s*)?[⌴⌵]|↧|{NUMBER}\s*°\s*{_SINK}|(?:{_SINK}|(?i:c'?bore|counterbore|sf|spotface|for))\s+[MØ#\d]"
    r"|\d*\s*[xX]?\s*M\d|[A-Za-z][A-Za-z ]{2,}$)"
)
DRILL = re.compile(rf"\s*Ø\s*({NUMBER})\s*(?:↧|THRU)")
SCREW = re.compile(rf"\s*(?:\d+\s*[-xX×]\s*)?M\s?({NUMBER})")
HOLE = re.compile(r"[Ø⌴⌵↧]|THRU|^\s*(\d+\s*[xX]\s*)?M\d")
COUNT = re.compile(r"\d{1,3}\s*[xX×]")
LAY = re.compile(r"[=⏊XMCRP]")


def group_page(characters: list[Character], strokes: list[Stroke]) -> list[Group]:
    printed = [c for c in characters if c.text.strip()]
    if not printed:
        return []
    everything = characters + _drawn_signs(printed, characters, strokes)
    turns: dict[int, list[Character]] = defaultdict(list)
    for c in everything:
        turns[_same_turn(turns, c.angle)].append(c)
    groups: list[Group] = []
    for members in turns.values():
        runs = join_characters(members)
        ruling = Ruling.of(strokes, runs[0].way) if runs else None
        if ruling:
            runs = part_signs(join_fractions(runs, ruling), ruling)
        runs = join_ends(_add_tolerances(part_ends(join_counts(_far_signs(runs)))))
        if ruling:
            for run in runs:
                run.cell = find_cell(ruling, run.left, run.low, run.right, run.high, run.size)
                if run.cell:
                    sides = box_sides(ruling, run.cell, run.size)
                    run.boxed, run.box_in_doubt = sides >= 2, 2 <= sides < 4
            signs = _drawn_cells(runs, ruling, strokes)
            runs += signs
        runs = _frames(runs)
        runs = _stack_limits(runs, ruling) if ruling else runs
        runs = _stack_lines(_add_counts(runs))
        groups += _add_lay(runs)
    return sorted(groups, key=lambda g: (round(g.box[1]), g.box[0]))


def _drawn_signs(printed: list[Character], characters: list[Character], strokes: list[Stroke]) -> list[Character]:
    """Signs drawn as lines. How large one may be depends on the text beside it, and a sheet has several sizes."""
    sizes = sorted(
        {round(c.size, 1) for c in printed if c.text.isdigit()} or {statistics.median(c.size for c in printed)}
    )
    found = []
    while sizes:
        together = [s for s in sizes if s <= 1.25 * sizes[0] + 0.1]
        sizes = sizes[len(together) :]
        # The nearest text decides, so a sign beside another size is left to its own round
        texts = [c for c in characters if together[0] - 0.06 <= c.size <= together[-1] + 0.06]
        near = strokes_near(texts, strokes, together[-1])
        known = {id(s) for s in near}
        far = rings([s for s in strokes if id(s) not in known], together[-1])
        signs = read_signs(find_marks(near, together[-1]), characters, far)
        found += [s for s in signs if together[0] - 0.06 <= s.size <= together[-1] + 0.06]
    return found


def _same_turn(turns: dict[int, list[Character]], angle: float) -> int:
    for known, members in turns.items():
        if turned(members[0].angle, angle) < 1.5:
            return known
    return len(turns)


def _far_signs(runs: list[Group]) -> list[Group]:
    """A diameter sign some way in front of its number, because a frame stands around the number."""
    for sign in [r for r in runs if r.text.strip() == "Ø"]:

        def fits(run: Group, sign: Group = sign) -> float | None:
            gap = (run.left - sign.right) / run.size
            level = abs(run.baseline - sign.baseline) < 0.45 * run.size
            return gap if level and 0 < gap < 2 and re.match(NUMBER, run.text) else None

        host = take([r for r in runs if r is not sign], fits)
        if host:
            joined = merge(sign, host, f"Ø {host.text.strip()}")
            joined.low, joined.high, joined.size = host.low, host.high, host.size
            runs = [joined if r is host else r for r in runs if r is not sign]
    return runs


def _add_tolerances(runs: list[Group]) -> list[Group]:
    """Puts tolerances behind their size. Two that stand over each other go together."""
    loose = [r for r in runs if TOLERANCE.fullmatch(r.text.strip())]
    pairs: list[Group] = []
    used: set[int] = set()
    for a in loose:
        for b in loose:
            if a is b or id(a) in used or id(b) in used or not (SIGNED.match(a.text) or SIGNED.match(b.text)):
                continue
            if "±" in a.text + b.text:
                continue  # It holds both limits already. Two of them are rows of a table
            size = max(a.size, b.size)
            rise = (a.baseline - b.baseline) / size
            overlap = min(a.right, b.right) - max(a.left, b.left)
            if 0.6 < rise < 1.35 and overlap > 0.4 * min(a.right - a.left, b.right - b.left):
                pairs.append(merge(a, b, f"{a.text.strip()}/{b.text.strip()}"))
                used |= {id(a), id(b)}
    single = [r for r in loose if id(r) not in used and SIGNED.match(r.text)]
    others = [r for r in runs if id(r) not in used and r not in single]
    for tolerance in pairs + single:
        middle = (tolerance.low + tolerance.high) / 2
        stacked = "/" in tolerance.text

        def fits(run: Group, t: Group = tolerance, middle: float = middle, stacked: bool = stacked) -> float | None:
            gap = (t.left - run.right) / run.size
            off = abs(middle - (run.low + run.high) / 2) / run.size
            if not TAKES_TOLERANCE.search(run.text) or not -0.3 < gap < (1.1 if stacked else 0.7):
                return None
            return gap if off < 0.6 and t.size < 1.15 * run.size else None

        host = take(others, fits)
        if host is None:
            others.append(tolerance)
            continue
        others[others.index(host)] = merge(host, tolerance, f"{host.text.strip()} {tolerance.text}")
    return _join_rest(others)


def _join_rest(runs: list[Group]) -> list[Group]:
    """Text that goes on behind a tolerance, such as x45° in 1,7 ±0,3 x45°."""
    for run in [r for r in runs if re.match(r"\s*[xX]\s*\d", r.text)]:

        def fits(other: Group, run: Group = run) -> float | None:
            gap = (run.left - other.right) / run.size
            level = abs(run.baseline - other.baseline) < 0.35 * run.size
            return gap if level and -0.3 < gap < 0.6 and re.search(r"[±/]", other.text) else None

        host = take([r for r in runs if r is not run], fits)
        if host:
            runs = [r for r in runs if r is not run]
            runs[runs.index(host)] = merge(host, run, host.text + run.text)
    return runs


def _drawn_cells(runs: list[Group], ruling: Ruling, strokes: list[Stroke]) -> list[Group]:
    """The sign in each cell before a number that holds lines and no text, read or unread."""
    found = []
    for run in list(runs):
        if not run.cell or not re.match(r"Ø?\s*[.,]?\d", run.text):
            continue
        cell = cell_before(ruling, run.cell, run.size)
        inside = [r for r in runs if cell and _stands_in(r, cell)]
        if not cell or any(r.text.strip() != UNREAD for r in inside):
            continue
        near = 0.05 * run.size
        shape = []
        for stroke in strokes:
            points = [run.way.local(p) for p in stroke.points]
            left, low, right, high = around(points)
            between = left > cell.left + near and right < cell.right - near
            if between and low > cell.low + near and high < cell.high - near:
                shape.append([(x / run.size, y / run.size) for x, y in points])
        if shape:
            x, y = run.way.page((cell.left + 0.2 * run.size, run.baseline))
            width = cell.right - cell.left - 0.4 * run.size
            sign = make([Character(frame_sign(shape), x, y, run.angle, run.size, width, drawn=True)])
            sign.cell, sign.boxed = cell, True
            found.append(sign)
            for r in inside:
                runs.remove(r)
    return found


def _stands_in(run: Group, cell: Cell) -> bool:
    if run.cell:
        return abs(run.cell.left - cell.left) < 1 and run.cell.low == cell.low
    return run.text.strip() == UNREAD and cell.left < run.left < cell.right and cell.low < run.baseline < cell.high


def _frames(runs: list[Group]) -> list[Group]:
    """Cells of a GD&T frame that stand side by side. A tall cell belongs to every row it touches."""
    cells = [r for r in runs if r.cell]
    used: set[int] = set()
    frames = []
    for first in cells:
        if first.text.strip() not in GEOMETRY_SIGNS + UNREAD:
            continue
        frame, last = first, first
        while True:
            assert last.cell is not None
            edge = last.cell.right
            row = (first.low + first.high) / 2

            def fits(run: Group, edge: float = edge, row: float = row) -> float | None:
                if run.cell is None or not run.cell.low < row < run.cell.high:
                    return None
                off = abs(run.cell.left - edge)
                return off if off < 0.15 * run.size and run.left > edge - 0.1 * run.size else None

            following = take(cells, fits)
            if following is None:
                break
            frame = merge(frame, following, f"{frame.text.strip()} {following.text.strip()}")
            used.add(id(following))
            last = following
        if last is not first:
            frame.boxed, frame.cell = False, None
            used.add(id(first))
            frames.append(frame)
    return [r for r in runs if id(r) not in used] + frames


def _stack_limits(runs: list[Group], ruling: Ruling) -> list[Group]:
    """A size printed as its two limits, such as 25.02 over 24.98."""
    plain = [r for r in runs if re.fullmatch(r"\s*Ø?\s*\d*[.,]\d+\s*", r.text) and not r.cell]
    used: set[int] = set()
    joined = []
    for above in plain:
        for below in plain:
            if above is below or {id(above), id(below)} & used:
                continue
            size = max(above.size, below.size)
            rise = (above.baseline - below.baseline) / size
            level = min(abs(above.left - below.left), abs(above.right - below.right)) < 0.3 * size
            if not 0.8 < rise < 1.35 or not level or min(above.size, below.size) < 0.95 * size:
                continue
            high, low = (r.text.strip().lstrip("Ø ").replace(",", ".") for r in (above, below))
            if len(high.partition(".")[2]) != len(low.partition(".")[2]):
                continue
            if not Decimal("0.98") * Decimal(high) < Decimal(low) < Decimal(high):
                continue
            middle = (above.left + above.right) / 2
            between = any(
                below.baseline + 0.5 * size < at < above.baseline and a < middle < b for at, a, b in ruling.flat
            )
            if not between:  # A line between them belongs to one of two sizes
                joined.append(merge(above, below, f"{above.text.strip()}/{below.text.strip()}"))
                used |= {id(above), id(below)}
    return [r for r in runs if id(r) not in used] + joined


def _add_counts(runs: list[Group]) -> list[Group]:
    """A count in a line of its own over the size, such as 4X over 14.00."""
    for count in [r for r in runs if COUNT.fullmatch(r.text.strip()) and not r.cell]:

        def close(way: int, other: Group, count: Group = count) -> float | None:
            rise = way * (count.baseline - other.baseline) / count.size
            overlap = min(count.right, other.right) - max(count.left, other.left)
            alike = 0.85 < count.size / other.size < 1.18 and not other.cell
            size = re.match(rf"\s*(?:Ø|S?R|M)?\s*{NUMBER}(?!\s*[xX]\s*$)", other.text)
            fits = alike and size and 0.7 < rise < 1.6 and overlap > 0.4 * (count.right - count.left)
            return rise if fits else None

        below = take(runs, partial(close, 1))
        above = take(runs, partial(close, -1))
        if below and (not above or (close(1, below) or 0) < 0.8 * (close(-1, above) or 0)):
            joined = merge(count, below, f"{count.text.strip()} {below.text.strip()}")
            joined.low, joined.size = below.low, below.size
            runs = [joined if r is below else r for r in runs if r is not count]
    return runs


def _stack_lines(runs: list[Group]) -> list[Group]:
    """The second line of a hole callout, such as a counterbore under its hole."""
    for below in sorted(runs, key=lambda r: -r.baseline):
        drill = DRILL.match(below.text)
        if not (CONTINUES.match(below.text) or drill):
            continue

        def fits(above: Group, below: Group = below, drill: re.Match[str] | None = drill) -> float | None:
            rise = (above.baseline - below.baseline) / below.size
            if drill:  # Only under a thread that is larger
                screw = SCREW.match(above.text)
                if not screw or " / " in above.text or not _number(drill[1]) < _number(screw[1]):
                    return None
            overlap = min(above.right, below.right) - max(above.left, below.left)
            alike = 0.85 < above.size / below.size < 1.18
            # Both lines may stand in one box. Two cells are rows of a table
            if not HOLE.search(above.text) or not _in_one_box(above, below) or not alike or not 0.7 < rise < 1.45:
                return None
            # Two equal lines are two callouts, for two holes
            if above.text.strip() == below.text.strip() or overlap < 0.4 * (below.right - below.left):
                return None
            return rise

        host = take([r for r in runs if r is not below], fits)
        if host:
            joined = merge(host, below, f"{host.text.strip()} / {below.text.strip()}")
            joined.low, joined.size = below.low, below.size  # The next line is measured from here
            if joined.boxed:  # A frame around a whole note does not make its sizes theoretically exact
                joined.boxed = False
            runs = [joined if r is host else r for r in runs if r is not below]
    return runs


def _in_one_box(above: Group, below: Group) -> bool:
    """Whether two lines stand in no box, or both in the same one. Two rows of a table do not."""
    cell = above.cell or below.cell
    if cell is None:
        return True
    slack = 0.3 * below.size
    return all(
        g.left > cell.left - slack
        and g.right < cell.right + slack
        and g.low > cell.low - slack
        and g.high < cell.high + slack
        for g in (above, below)
    )


def _number(text: str) -> Decimal:
    return Decimal(text.replace(",", "."))


def _add_lay(runs: list[Group]) -> list[Group]:
    """The sign for the direction of machining marks, right of and below a roughness value."""
    for lay in [r for r in runs if LAY.fullmatch(r.text.strip())]:

        def fits(value: Group, lay: Group = lay) -> float | None:
            gap = (lay.left - value.right) / value.size
            drop = (value.baseline - lay.baseline) / value.size
            number = re.fullmatch(r"\s*(R[az]\s*)?\d+([.,]\d+)?\s*", value.text)
            return gap + drop if number and not value.cell and 0 < gap < 1.2 and 0.8 < drop < 2 else None

        if lay.cell:
            continue
        host = take([r for r in runs if r is not lay], fits)
        if host:
            joined = merge(host, lay, f"{host.text.strip()} {lay.text.strip()}")
            runs = [joined if r is host else r for r in runs if r is not lay]
    return runs
