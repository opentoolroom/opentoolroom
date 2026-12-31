# SPDX-License-Identifier: Apache-2.0
"""Reads the title block. A value counts only beside its printed label, and nothing is guessed."""

import re
from collections.abc import Iterator

from .areas import Areas, Field, Table
from .labels import COLUMN, DATE, MAKER, fitting, label_of, starts_field
from .runs import Group

TOLERANCE_NOTE = re.compile(
    r"(?:DIN\s+(?:EN\s+)?)?ISO\s*(?:8015|22081|2768(?:-[12](?=\D|$))?(?::\s*\d{4})?(?:\s*[-–]?\s*(?:[fmcvFMCV](?:[HKLhkl]|\s[HKL])?|(?i:very\s+coarse|coarse|medium|fine))\b|\s*\((?i:coarse|medium|fine)\))?(?::\s*\d{4})?)"
    r"|GB\s*/\s*T\s*1804(?:\s*-\s*\d{4})?\s*-?\s*[fmcv](?![A-Za-z])|JIS\s*B\s*0405(?:\s*[-:]\s*\d{4})?\s*-?\s*[fmcv](?![A-Za-z])"
)
# The shop's own rule, such as "UNLESS OTHERWISE SPECIFIED ±0.1" or ".XX ±0.05"
OWN_TOLERANCE = re.compile(
    r"(?:.*\b(?:UNLESS\s+OTHERWISE|GENERAL|LINEAR|ANGULAR|TOLERANCES?|COUNTERBORES?)\b.*|\s*[X0]?[.,]X{1,4}\b.*)±\s*[\d.,]+.*",
    re.I,
)
# The same rule in a table: the name in one cell, its value in the next
TOLERANCE_NAME = re.compile(
    r"(?:[X0]?[.,]X{1,4}|X[.,]?)\s*°?|(?:ONE|TWO|THREE|FOUR)\s+PLACES?\s+DECIMALS?|LINEAR:?|ANG(?:LES?|ULAR):?", re.I
)
TOLERANCE_VALUE = re.compile(r"(?:±|\+/-)\s*[.,]?\d[\d.,]*\s*(?:°|DEG\.?)?", re.I)
TOLERANCE_FIELD = re.compile(r"(?:GENERAL\s+)?TOLERANCES?\s*:?", re.I)
BARE_TOLERANCE = re.compile(r"(?:±|\+/-)?\s*\d*[.,]?\d+\s*mm", re.I)
# The data format has no place for it, so it is only reported
FINISH = re.compile(r"(?:(?:SURFACE\s*)?(?:FINISH|TEXTURE|ROUGHNESS|TREATMENT)|COATING)\s*(?:[:\uff1a]\s*(.*))?", re.I)
DETAIL = re.compile(r"\b(?:DETAIL|SECTION|SCHNITT|DETTAGLIO|SEZIONE|CORTE|COUPE)\b", re.I)


def read_title_block(areas: Areas) -> dict[str, str]:
    """The fields that are printed with a label."""
    found: dict[str, str] = {}
    texts = [g for table in areas.title_blocks for g in _all(table)]
    for table in areas.title_blocks:
        for name, value in _labelled(table):
            found.setdefault(name, value)
    for g in areas.views:  # Some sheets print MATERIAL: ALUMINIUM as plain text
        if (named := label_of(g.text)) and named[0] != "other" and (value := fitting(*named)):
            found.setdefault(named[0], value)
    loose = areas.views + [g for table in areas.title_blocks for g in table.loose]
    for name, value in _open_fields(loose):
        found.setdefault(name, value)
    if "date" not in found and (date := _date_of_maker(areas.title_blocks + areas.other_tables)):
        found["date"] = date
    if tolerance := _general_tolerance(areas, texts):
        found["general_tolerance"] = tolerance
    for g in texts + areas.views:
        if angle := re.search(r"\b(FIRST|THIRD)[\s-]+ANGLE\b|第([一三])角", g.text, re.I):
            found["projection"] = (angle[1] or {"一": "first", "三": "third"}[angle[2]]).lower()
    return found


def unread_finish(table: Table) -> list[Group]:
    """The finish that a title block prints beside its label. An empty field gives nothing."""
    found: list[Group] = []
    for members in table.texts.values():
        named = [(g, m) for g in members if (m := FINISH.fullmatch(g.text.strip()))]
        labels = [g for g in members if starts_field(g.text) or any(g is label for label, _ in named)]
        values = [g for g in members if not any(g is label for label in labels) and fitting("other", g.text.strip())]
        for label, match in named:
            if fitting("other", match[1] or ""):
                found.append(label)
            else:
                found += [v for v in values if all(_far(label, v) <= _far(other, v) for other in labels)]
    return found


def _all(table: Table) -> list[Group]:
    return table.loose + [g for members in table.texts.values() for g in members]


def _labelled(table: Table) -> Iterator[tuple[str, str]]:
    descriptions = []
    names = []
    for place, members in table.texts.items():
        labels = [(g, n) for g in members if (n := label_of(g.text))]
        values = [g for g in members if not label_of(g.text)]
        for g, (name, behind) in labels:
            value = fitting(name, behind or _value_of(g, values, labels))
            if name == "other":
                if re.fullmatch(r"DESCRIPTION:?", g.text.strip(), re.I) and value:
                    descriptions.append(value)
                continue
            column = COLUMN.fullmatch(g.text.strip()) is not None
            if not value and not values and not column:
                value = _value_next_to(table, place, name)
            unit = re.search(r"\bk?g\b", g.text)
            if name == "weight" and unit and re.fullmatch(r"[\d.,]+", value):
                value = f"{value} {unit[0]}"
            if value:
                names.append(name)
                yield name, value
    if "title" not in names and len(descriptions) == 1:
        yield "title", descriptions[0]


def _value_next_to(table: Table, place: Field, name: str) -> str:
    """The value of a label that has a field of its own: in the next field of the row, or in the one below."""
    left, top, right, bottom = place.box
    found = []
    for other, members in table.texts.items():
        a, b, c, d = other.box
        beside = abs(a - right) < 2 and abs(b - top) < 2 and abs(d - bottom) < 2
        column = abs(a - left) < 2 and abs(c - right) < 2
        # A date can be told from any other text, so it may also stand above its label
        below = column and (abs(b - bottom) < 2 or (name == "date" and abs(d - top) < 2))
        # Another label there means that the values stand elsewhere
        if (beside or below) and not any(starts_field(g.text) for g in members):
            found.append(fitting(name, _joined(members)))
    found = [value for value in found if value]
    return found[0] if len(found) == 1 else ""


def _joined(members: list[Group]) -> str:
    return " ".join(g.text.strip() for g in sorted(members, key=lambda g: (round(g.box[1] / 6), g.box[0])))


def _value_of(label: Group, values: list[Group], labels: list[tuple[Group, tuple[str, str]]]) -> str:
    """The text in the same field. With several labels in one field it must be the nearest one's."""
    # A label that ends in a slash goes on in the next line. The value belongs to that one
    rivals = [other for other, _ in labels if not other.text.strip().endswith("/")]
    own = [v for v in values if all(_far(label, v) <= _far(other, v) for other in rivals)]
    return _joined(own)


def _far(a: Group, b: Group) -> float:
    p, q = a.box, b.box
    return max(0, q[0] - p[2], p[0] - q[2]) + max(0, q[1] - p[3], p[1] - q[3])


def _open_fields(texts: list[Group]) -> Iterator[tuple[str, str]]:
    """Labels without lines around them. The value is on the same line behind it, or right below it."""
    details = any(DETAIL.search(g.text) for g in texts)
    found: dict[str, set[str]] = {}
    for g in texts:
        named = label_of(g.text)
        if not named or named[0] == "other" or named[1] or COLUMN.fullmatch(g.text.strip()):
            continue
        name = named[0]
        if name == "scale" and details:
            continue  # It can be the scale of one view
        values = []
        for other in texts:
            if other is g or other.angle != g.angle or starts_field(other.text):
                continue
            size = max(g.size, other.size)
            gap, drop = (other.left - g.right) / size, (g.baseline - other.baseline) / size
            behind = abs(drop) < 0.3 and -0.2 < gap < 3
            below = 0.7 < drop < 2 and abs(other.left - g.left) < 0.6 * size
            if (behind or below) and (value := fitting(name, other.text.strip())):
                values.append(value)
        if len(values) == 1:
            found.setdefault(name, set()).add(values[0])
    for name, choice in found.items():
        if len(choice) == 1:
            yield name, choice.pop()


def _date_of_maker(tables: list[Table]) -> str:
    """The date behind the name of the person who made the drawing, when no field is called date."""
    dates = set()
    for table in tables:
        for place, members in table.texts.items():
            if not any(MAKER.fullmatch(g.text.strip()) for g in members):
                continue
            row = [f for f in table.texts if abs(f.box[1] - place.box[1]) < 2 and abs(f.box[3] - place.box[3]) < 2]
            fields = [place, *(f for f in row if f.box[0] > place.box[0])]
            texts = [DATE.search(g.text) for f in fields for g in table.texts[f]]
            dates |= {found[0] for found in texts if found}
    return dates.pop() if len(dates) == 1 else ""


def _general_tolerance(areas: Areas, texts: list[Group]) -> str:
    names: list[str] = []
    for g in texts + areas.views:
        for match in TOLERANCE_NOTE.finditer(g.text):
            if (name := " ".join(match[0].split())) not in names:
                names.append(name)
    own = [g.text.strip() for g in texts + areas.views if OWN_TOLERANCE.fullmatch(g.text.strip().replace("+/-", "±"))]
    for table in areas.title_blocks:
        for members in table.texts.values():  # A field of its own, such as Tolerance: 0.1mm
            inside = [g.text.strip() for g in members]
            if len(inside) == 2 and any(TOLERANCE_FIELD.fullmatch(text) for text in inside):
                own += [text for text in inside if BARE_TOLERANCE.fullmatch(text)]
    for table in areas.title_blocks + areas.other_tables + areas.unknown_tables:
        own += _tolerance_rows(_all(table))
    if own or any(re.search(r"2768|1804|0405", n) for n in names):
        return "; ".join([", ".join(names)] * bool(names) + own)
    return ""


def _tolerance_rows(texts: list[Group]) -> list[str]:
    """Rows such as X.XX | ±0.010, joined to one text each."""
    rows = []
    for value in texts:
        if not TOLERANCE_VALUE.fullmatch(value.text.strip()):
            continue
        before = [
            g
            for g in texts
            if g.angle == value.angle
            and abs(g.baseline - value.baseline) < 0.3 * value.size
            and 0 < value.left - g.right < 10 * value.size
        ]
        name = max(before, key=lambda g: g.right, default=None)
        if name and TOLERANCE_NAME.fullmatch(name.text.strip()):
            rows.append((name.box[1], f"{name.text.strip()} {value.text.strip()}"))
    return [row for _, row in sorted(rows)]
