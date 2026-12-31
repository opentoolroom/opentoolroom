# SPDX-License-Identifier: Apache-2.0
"""Finds values that may be wrong, and says on each what to check."""

import re
from collections import Counter
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from .areas import Areas
from .characters import NUMBER
from .geometry import turned
from .runs import Group
from .support import Surroundings, has_dimension_line

if TYPE_CHECKING:
    from .page import PageReading

FINISH = "Taken as surface finish because of the sign around it"
ZERO = re.compile(r"0+(?:[.,]0+)?")
COUNT = re.compile(r"\d{1,3}\s*[-xX×]")
WELD = re.compile(r"[az]\s*\d+")  # The thickness of a weld. Its length stands behind it
SERIES = re.compile(r"(\d+)([.,])(\d)")


def settle_finish(page: "PageReading") -> None:
    """A finish sign with words such as OTHER SURFACES in front of it leaves no doubt."""
    for g, fields in page.read:
        if FINISH not in fields.get("flags", []):
            continue
        for other in page.loose:
            level = other.angle == g.angle and abs(other.baseline - g.baseline) < 2 * g.size
            words = re.search(r"\bSURFACES?\b|^\s*OTHERS?\s*$|^\s*ALL\s*$", other.text, re.I)
            if level and -1 < (g.left - other.right) / g.size < 3 and words:
                page.not_read = [n for n in page.not_read if n["box"] != [round(v, 1) for v in other.box]]
                fields["flags"].remove(FINISH)
                if not fields["flags"]:
                    del fields["flags"]
                break


def flag_halves(page: "PageReading") -> None:
    """Flags a value when the line above, below or behind it was not read with it.

    Half a callout looks complete, so it is worse than one that is missing.
    """
    for g, fields in page.read:
        for other in page.loose:
            if turned(other.angle, g.angle) > 1 or not 0.4 < other.size / g.size < 1.2:
                continue
            rise = abs(g.baseline - other.baseline) / g.size
            overlap = min(g.right, other.right) - max(g.left, other.left)
            behind = -0.3 < (other.left - g.right) / g.size < 1.5
            stacked = 0.7 < rise < 1.6 and overlap > 0.4 * min(g.right - g.left, other.right - other.left)
            tolerance = rise < 1 and behind and re.match(r"\s*[+±-]\s*[.,]?\d", other.text)
            # A count in front, or a number that is a piece of a longer name
            gap = max(other.left - g.right, g.left - other.right) / g.size
            in_line = rise < 0.3 and -0.6 < gap < 0.8 and not ZERO.fullmatch(other.text.strip())
            count = rise < 0.3 and COUNT.fullmatch(other.text.strip()) and 0 < g.left - other.right < 2.5 * g.size
            weld = rise < 0.3 and WELD.fullmatch(other.text.strip()) and 0 < g.left - other.right < 15 * g.size
            # Words some way behind it, such as an abbreviation that the reader does not know
            words = re.fullmatch(r"\W*[^\W\d_]+\.?(?:\s+[^\W\d_]+\.?){0,2}\W*", other.text)
            far = rise < 0.3 and words and 0 < other.left - g.right < 3 * g.size
            if stacked or tolerance or in_line or count or weld or far:
                fields.setdefault("flags", []).append(f"It may go on in the text beside it: {other.text.strip()}")


def flag_pairs(page: "PageReading", lines: Surroundings) -> None:
    """Two sizes close over each other, without a line between them, could be two limits of one size."""
    bare = [
        (g, f) for g, f in page.read if re.fullmatch(NUMBER, g.text.strip()) and f["kind"] == "length" and not g.boxed
    ]
    for over, one in bare:
        for under, two in bare:
            rise = (over.baseline - under.baseline) / over.size
            together = abs(over.left - under.left) < 0.3 * over.size or abs(over.right - under.right) < 0.3 * over.size
            values = sorted(Decimal(g.text.strip().replace(",", ".")) for g in (over, under))
            # Two limits of one size are close to each other. Sizes in one row can be anything
            close = values[0] > Decimal("0.9") * values[1] or not _row([over, under], [g for g, _ in page.read])
            if over.angle != under.angle or not 0.6 < rise < 1.25 or not together or not close:
                continue
            wide = (over.right - over.left) / over.size
            between = any(
                abs(a[1] - b[1]) < 0.05 and -0.5 < a[1] < 0.1 and min(a[0], b[0]) < wide / 2 < max(a[0], b[0])
                for (a, b), _ in lines.near(over)
            )
            if not between:
                for fields, other in ((one, under), (two, over)):
                    note = f"It stands together with {other.text.strip()}. They could be two limits of one size"
                    fields.setdefault("flags", []).append(note)


def flag_two_holes(page: "PageReading") -> None:
    """A hole on the line right below another one. They could be the two halves of one callout."""
    holes = [(g, f) for g, f in page.read if re.search("[Ø⌴⌵]", g.text) and f["kind"] in ("diameter", "thread")]
    for above, one in holes:
        for below, two in holes:
            rise = (above.baseline - below.baseline) / below.size
            overlap = min(above.right, below.right) - max(above.left, below.left)
            alike = above.angle == below.angle and above.text.strip() != below.text.strip()
            if alike and 0.7 < rise < 1.45 and overlap > 0.4 * (below.right - below.left):
                for fields, other in ((one, below), (two, above)):
                    note = f"Another hole stands on the next line, and could belong to it: {other.text.strip()}"
                    fields.setdefault("flags", []).append(note)


def _row(pair: list[Group], groups: list[Group]) -> bool:
    """True when a third size stands in one row with the two."""
    g = pair[0]
    row = [o for o in groups if o.angle == g.angle and abs(o.size - g.size) < 0.1 * g.size]
    left, right = (
        sum(abs(getattr(o, side) - getattr(g, side)) < 0.3 * g.size for o in row) for side in ("left", "right")
    )
    return max(left, right) > 2


def flag_names(areas: Areas, page: "PageReading", lines: Surroundings) -> None:
    """A small whole number can be the name of a hole or of a row in a table."""
    rows = set()
    for table in areas.unknown_tables:
        texts = [g for members in table.texts.values() for g in members] + table.loose
        first = min((g.left for g in texts if g.angle == 0 and g.text.strip().isdecimal()), default=0)
        rows |= {g.text.strip() for g in texts if g.angle == 0 and g.left < first + 2 * g.size}
    for g, fields in page.read:
        text = g.text.strip()
        if not re.fullmatch(r"\d{1,2}", text):
            continue
        if text in rows:
            fields.setdefault("flags", []).append("It could be a name, because a table on the sheet has a row with it")
        elif g.boxed and not has_dimension_line(g, _outside_box(g, lines.near(g))):
            fields.setdefault("flags", []).append("A small number in a box could also point to a note or a table")


def _outside_box(g: Group, near: list[Any]) -> list[Any]:
    """Without the four sides of the box, which are no dimension lines."""
    if not g.cell:
        return near
    left, right = (g.cell.left - g.left) / g.size - 0.1, (g.cell.right - g.left) / g.size + 0.1
    return [((a, b), s) for (a, b), s in near if not all(left < p[0] < right and -1.5 < p[1] < 2 for p in (a, b))]


def series(groups: list[Group]) -> tuple[set[str], set[str]]:
    """Names such as 1.1, 1.2, 1.3: certain when the sizes on the sheet have a comma, else in doubt."""
    found: dict[tuple[str, str], list[int]] = {}
    marks: Counter[str] = Counter()
    for g in groups:
        text = g.text.strip()
        marks.update(re.findall(r"\d([.,])\d", text))
        if one := SERIES.fullmatch(text):
            found.setdefault((one[1], one[2]), []).append(int(one[3]))
    certain: set[str] = set()
    doubtful: set[str] = set()
    for (whole, mark), members in found.items():
        if len(set(members)) >= 3 and sorted(set(members)) == list(range(1, len(set(members)) + 1)):
            other = marks["," if mark == "." else "."]
            names = {f"{whole}{mark}{n}" for n in members}
            if other > 2 * marks[mark]:
                certain |= names
            else:
                doubtful |= names
    return certain, doubtful
