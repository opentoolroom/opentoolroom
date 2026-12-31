# SPDX-License-Identifier: Apache-2.0
"""Reads one page: every text ends as a value, a note, left out with a reason, or not read."""

import re
from dataclasses import dataclass, field
from typing import Any

from .areas import Areas, split_areas, split_at_rules
from .characters import NUMBER, UNREAD, Character
from .coverage import LOST, UNUSED, is_complete, lost_text
from .doubts import FINISH, ZERO, flag_halves, flag_names, flag_pairs, flag_two_holes, series, settle_finish
from .fractions import SLASH
from .geometry import Box
from .group import group_page
from .labels import label_of
from .outlines import REASON, find_outlined
from .parse import MODIFIERS, SIGNS, Fields, parse
from .runs import Group, make
from .shapes import Stroke
from .support import Surroundings, has_dimension_line, in_balloon, in_finish_sign, in_round_frame, ring_behind
from .title_block import read_title_block, unread_finish

VIEW = re.compile(r"(?:(?:SECTION|DETAIL|VIEW)\s+)?[A-Z](?:\s*[-–,]\s*[A-Z])*\s*(?:\(\s*\d+\s*:\s*\d+\s*\))?", re.I)
SCALE = re.compile(r"\(?\s*(?:SCALE\s*:?\s*)?\d+\s*:\s*\d+\s*\)?", re.I)
WORD = re.compile(r"[^\W\d_]{3,}")
CALLOUT_WORDS = {
    "THRU", "THR", "THROUGH", "ALL", "TYP", "MIN", "MAX", "DEEP", "REF", "PLCS", "PLS", "PLACES", "HOLES", "HOLE",
    "THREAD", "THD", "TAP", "TAPPED", "CBORE", "CSK", "SPOTFACE", "UNC", "UNF", "BSP", "NPT", "DIA", "RAD", "EQ",
    "SPACED", "EQUALLY", "FORMED", "BOTH", "SIDES", "FAR", "NEAR", "SIDE", "DRILL", "REAM", "CHAMFER", "INCH",
}  # fmt: skip
SIZE_INSIDE = re.compile(
    rf"[Ø±{SLASH}⌴⌵↧°{''.join(SIGNS)}{MODIFIERS}]|\bM\d|\bR\d|\d\s*[xX×]\s*\d"
    rf"|\[\D?{NUMBER}\]|\d\s*(?:mm|MM|inch|INCH)\b|\d\s*THRU?\b|\d/\d+\s*(?:-\s*\d+\s*)?(?:in\b|UN)"
)
SIZE_FIRST = re.compile(rf"{NUMBER}(?:\s+[^\W\d_]\S*){{1,3}}")
STARS = re.compile(r"(?<=[\d°)])\s*(\*{1,3})$")
WORDS_BEHIND = re.compile(r"(.*(?:\d|THRU))\s+(?:/\s+)?([A-Za-z]{3,}(?: [A-Za-z]+)*)")
WORDS_BEFORE = re.compile(r"([A-Z]{3,}(?: [A-Z]{3,}){0,2}) (C\s*[\d.,]*\d)")
STAR_NOTE = re.compile(r"(?:\d+\s*[.)]?\s*)?(\*{1,3})\s*[-–:]?\s*([^\W\d_].*)")
REFERENCE = re.compile(r"\bREF|СПРАВ", re.I)  # Russian sheets print the same note
BEND = re.compile(rf"(?:UP|DOWN)\s*{NUMBER}\s*°\s*R\s*{NUMBER}", re.I)
NO_SIZE = "No size was read here without a doubt. The sizes may be drawn as lines instead of text"


@dataclass(slots=True)
class PageReading:
    groups: list[Group]
    callouts: list[Fields] = field(default_factory=list)
    not_read: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    datums: list[str] = field(default_factory=list)
    title_block: dict[str, str] = field(default_factory=dict)
    left_out: list[dict[str, str]] = field(default_factory=list)
    read: list[tuple[Group, Fields]] = field(default_factory=list)
    loose: list[Group] = field(default_factory=list)  # Notes and what was not read
    aside: list[Group] = field(default_factory=list)  # Left out for a reason, and datum letters


def read_page(characters: list[Character], strokes: list[Stroke], width: float, height: float) -> PageReading:
    lines = Surroundings(strokes)
    groups = split_at_rules(group_page(characters, strokes), strokes, width, height)
    groups = [part for g in groups for part in _two_sizes(g, lines)]
    areas = split_areas(groups, strokes, width, height)
    page = PageReading(groups, title_block=read_title_block(areas))
    _leave_out_tables(areas, page, lines)
    names, doubtful = series(areas.views)
    numbers = _note_numbers(areas.views)
    stars = {n[1]: n[2] for g in groups if (n := STAR_NOTE.fullmatch(g.text.strip()))}
    framed = _inspection_frames(areas.views, lines)
    for g in areas.views:
        text = g.text.strip()
        near = lines.near(g)
        if g.boxed and re.fullmatch(r"[A-Z]{1,2}", text):
            page.aside.append(g)
            if text not in page.datums:
                page.datums.append(text)
        elif text.isdecimal() and in_balloon(g, near) and not (id(g) in framed and has_dimension_line(g, near)):
            _leave_out(g, page, "item number")
        elif id(g) in numbers:
            _leave_out(g, page, "number of a note")
        elif text in names:
            _leave_out(g, page, "name of a hole or point")
        elif ZERO.fullmatch(text) and not (has_dimension_line(g, near) and _in_row(g, areas.views)):
            _miss(g, page, "A zero that stands in no row of sizes")
        elif BEND.fullmatch(text):
            page.notes.append(text)
            _miss(g, page, "Bend notes are not read as values yet")
        elif _beside_words(g, areas.views) or _ends_sentence(g, areas.views):
            _note(g, page)
        elif (fields := _callout(g, near, text in doubtful, stars)) is not None:
            if framed.get(id(g)):
                fields.setdefault("flags", []).append(framed[id(g)])
            page.callouts.append(fields)
            page.read.append((g, fields))
        elif text == "Ø":
            _miss(g, page, "This diameter sign has no number beside it")
        elif VIEW.fullmatch(text) or SCALE.fullmatch(text) or re.fullmatch(r"[^\w\ufffd]+|[^\W\d_]{1,2}", text):
            _leave_out(g, page, "name of a view or section")
        elif label_of(text) or _is_prose(text):
            _note(g, page)
        elif UNREAD in text:
            _miss(g, page, "A sign here was not recognised")
        else:
            _miss(g, page, "This text does not fit any callout that the reader knows")
    settle_finish(page)
    flag_halves(page)
    flag_pairs(page, lines)
    flag_two_holes(page)
    flag_names(areas, page, lines)
    if len(strokes) > 100 and all("flags" in fields for fields in page.callouts):
        page.not_read.append({"box": rounded(areas.frame), "reason": NO_SIZE})
    page.not_read += [{"box": rounded(b), "reason": REASON} for b in find_outlined(strokes, characters, areas.frame)]
    report_lost(characters, page)
    page.callouts.sort(key=lambda c: (round(c["box"][1]), c["box"][0]))
    return page


def report_lost(characters: list[Character], page: PageReading) -> None:
    """Adds everything that is in no value, note or other list to what was not read."""
    kept = {id(fields) for fields in page.callouts}
    read = [g for g, fields in page.read if id(fields) in kept]
    for g in lost_text(characters, page.groups, [*read, *page.loose, *page.aside]):
        _miss(g, page, LOST)


def _inspection_frames(groups: list[Group], lines: Surroundings) -> dict[int, str]:
    """Texts in a frame with round ends, each with the doubt that is left.

    Such a frame marks sizes for inspection, but a drawing could also use it for item numbers.
    """
    framed = [g for g in groups if re.search(r"\d", g.text) and in_round_frame(g, lines.near(g))]
    for g in framed:
        g.boxed = False  # Its straight sides are no box around a theoretical size
    certain = any(not g.text.strip().isdecimal() and parse(g.text) for g in framed)
    doubt = "" if certain else "It stands in a frame with round ends, so it could be an item number"
    return {id(g): doubt if g.text.strip().isdecimal() else "" for g in framed}


def _in_row(zero: Group, groups: list[Group]) -> bool:
    """True when other sizes stand in one row with a zero: they are all measured from its line."""
    for g in groups:
        alike = g.angle == zero.angle and abs(g.size - zero.size) < 0.1 * zero.size
        side = min(abs(g.left - zero.left), abs(g.right - zero.right)) < 1.1 * zero.size
        if alike and side and re.match(NUMBER, g.text.strip()) and not ZERO.fullmatch(g.text.strip()):
            return True
    return False


def _two_sizes(g: Group, lines: Surroundings) -> list[Group]:
    """Two sizes that a program printed so close that they look like one line of text."""
    found = re.fullmatch(rf"\s*({NUMBER})(\s+)({NUMBER})\s*", g.text)
    if not found or g.cell or re.fullmatch(r"\d{3}", found[3]):  # 10 000 is one number
        return [g]
    ink = [i for i, c in enumerate(g.characters) if c.text.strip()]
    start = ink[len(found[1])]
    parts = [make(g.characters[:start]), make(g.characters[start:])]
    if len(found[2]) < 2 and parts[1].left - parts[0].right < 0.45 * g.size:
        return [g]  # One usual space
    return parts if all(has_dimension_line(p, lines.near(p)) for p in parts) else [g]


def _callout(g: Group, near: list[Any], doubtful: bool, stars: dict[str, str]) -> Fields | None:
    text = g.text.strip()
    bare = re.fullmatch(NUMBER, text) is not None
    finish = bare and not g.boxed and in_finish_sign(g, near)
    star = STARS.search(text)
    fields = parse(STARS.sub("", text), g.boxed and text[0] not in SIGNS, finish)
    words = ""
    if fields is None and (behind := WORDS_BEHIND.fullmatch(text)):
        fields, words = parse(behind[1]), behind[2]
        if fields and fields["kind"] == "length":
            return None  # Such as 3 VIEWS
    elif fields is None and (before := WORDS_BEFORE.fullmatch(text)):
        fields, words = parse(before[2]), before[1]
    if fields is None:
        return None
    flags = fields.pop("flags", [])
    if words:
        flags.append(f"The words beside it are not stored: {words}")
    if star:
        meaning = stars.get(star[1])
        if meaning and REFERENCE.search(meaning) and "mark" not in fields:
            fields["mark"] = "bracketed"
        else:
            flags.append(f"Marked {star[1]}: {meaning}" if meaning else f"Marked {star[1]}, and no note explains it")
    if finish:
        flags.append(FINISH)
    if fields["kind"] == "length" and not finish and "upper" not in fields and not has_dimension_line(g, near):
        flags.append("No dimension line was found beside it")
    if fields.get("mark") == "boxed" and g.box_in_doubt:
        flags.append("It is not certain that the lines around it are a box")
    if re.fullmatch(r"C\d+", text):
        flags.append("Read as a chamfer of 45°, but it could be a name")
    if fields["kind"] == "length" and ring_behind(g, near):
        flags.append("A small circle stands behind it. It was taken as a hole, but could be a degree sign")
    if doubtful:
        flags.append("It could be a name, as in 1.1, 1.2, 1.3")
    fields |= {
        "text": text,
        "box": rounded(g.box),
        "read_by": "shape" if any(c.drawn for c in g.characters) else "text",
    }
    if not is_complete(g):
        flags.append(UNUSED)
    if "limits" in fields:
        flags.append("Read as two limits. They could also be two sizes, a range or a name")
    return fields | ({"flags": flags} if flags else {})


def _note_numbers(groups: list[Group]) -> set[int]:
    """The 1, 2, 3 in front of the lines of a list. One number alone is not a list."""
    found: list[tuple[int, Group]] = []
    for g in groups:
        if not (number := re.fullmatch(r"(\d{1,2})\s*[.)]?", g.text.strip())) or g.boxed:
            continue
        for other in groups:
            level = other.angle == g.angle and abs(other.baseline - g.baseline) < 0.15 * g.size
            alike = 0.8 < other.size / g.size < 1.25
            if level and alike and 0 < other.left - g.right < 3 * g.size and _is_prose(other.text):
                found.append((int(number[1]), g))
                break
    certain: set[int] = set()
    for number_, g in found:
        for next_, other in found:
            # The numbers of a list stand in one column and count down the page
            column = min(abs(g.left - other.left), abs(g.right - other.right)) < 0.3 * g.size
            if next_ == number_ + 1 and other.angle == g.angle and column and 0 < g.baseline - other.baseline:
                certain |= {id(g), id(other)}
    return certain


def _is_prose(text: str) -> bool:
    words = [w.upper() for w in WORD.findall(text)]
    return any(w not in CALLOUT_WORDS for w in words)


def _beside_words(g: Group, groups: list[Group]) -> bool:
    """A loose number in a sentence, such as the 3 in "version 3 of"."""
    if not re.fullmatch(r"[\d.,]+", g.text.strip()) or g.boxed:
        return False
    left = right = False
    for other in groups:
        if other is g or other.angle != g.angle or abs(other.baseline - g.baseline) > 0.1 * g.size:
            continue
        if abs(other.size - g.size) > 0.05 * g.size or not re.fullmatch(r"[^\W\d_]{2,}[.,]?", other.text.strip()):
            continue
        left = left or 0 < g.left - other.right < 1.5 * g.size
        right = right or 0 < other.left - g.right < 1.5 * g.size
    return left and right


def _ends_sentence(g: Group, groups: list[Group]) -> bool:
    """The last word of a note that went on in a new line, such as C0.5 with a full stop."""
    if not re.search(r"\d\.$", g.text.strip()):
        return False
    return any(
        o.angle == g.angle
        and abs(o.left - g.left) < 0.3 * g.size
        and 0.8 < (o.baseline - g.baseline) / g.size < 1.8
        and _is_prose(o.text)
        for o in groups
    )


def _note(g: Group, page: PageReading) -> None:
    text = g.text.strip()
    page.notes.append(text)
    if UNREAD in text:
        _miss(g, page, "A sign in this note was not recognised")
    elif SIZE_INSIDE.search(text) or SIZE_FIRST.fullmatch(text):
        _miss(g, page, "This note holds a size that was not read as a value")
    else:
        page.loose.append(g)


def _miss(g: Group, page: PageReading, reason: str) -> None:
    page.loose.append(g)
    page.not_read.append({"box": rounded(g.box), "reason": reason})


def _leave_out(g: Group, page: PageReading, reason: str) -> None:
    page.aside.append(g)
    page.left_out.append({"text": g.text.strip(), "reason": reason})


def _leave_out_tables(areas: Areas, page: PageReading, lines: Surroundings) -> None:
    for g in areas.border:
        _leave_out(g, page, "outside the frame")
    for g in areas.doubtful:
        _miss(g, page, "This number stands outside the drawing frame")
    finish = {id(g) for table in areas.title_blocks for g in unread_finish(table)}
    for table in areas.title_blocks + areas.other_tables:
        for g in [g for members in table.texts.values() for g in members]:
            if id(g) in finish:
                _miss(g, page, "The finish in the title block is not read as a value yet")
                continue
            _leave_out(g, page, "title block or revision table")
        for g in table.loose:  # In no field. A view can reach into the corner of a title block
            fields = parse(g.text)
            if fields and (fields["kind"] != "length" or has_dimension_line(g, lines.near(g))):
                _miss(g, page, "This size stands inside the title block or a table")
            else:
                _leave_out(g, page, "title block or revision table")
    for table in areas.unknown_tables:
        page.not_read.append({"box": rounded(table.box), "reason": "Tables are not read yet"})
        page.aside += [g for members in table.texts.values() for g in members] + table.loose


def rounded(box: Box) -> list[float]:
    return [round(v, 1) for v in box]
