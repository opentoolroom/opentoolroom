# SPDX-License-Identifier: Apache-2.0
"""Turns the text of one callout into fields.

A text must fit completely. If anything is left over, nothing is read, because
half a callout looks right and is wrong.
"""

import re
from decimal import Decimal
from typing import Any

from .characters import NUMBER as N
from .characters import UNREAD

Fields = dict[str, Any]

SIGNS = {
    "⏤": "straightness", "⏥": "flatness", "○": "circularity", "⌭": "cylindricity", "⌒": "line_profile",
    "⌓": "surface_profile", "∠": "angularity", "⏊": "perpendicularity", "∥": "parallelism", "⌖": "position",
    "◎": "concentricity", "⌯": "symmetry", "↗": "circular_runout", "⌰": "total_runout",
}  # fmt: skip
MODIFIERS = "ⓂⓁⓅⒻⓉⓊⒺ"

COUNT_FRONT = re.compile(
    r"(\d+)\s*[xX×]\s*(?=[ØRSMC⌴⌵(]|\d+(?:[.,]\d+)?\s*[xX×]\s*\d+(?:[.,]\d+)?\s*(?:°|THRU|↧))|(\d+)[xX×]\s+(?=[.,]?\d)"
    # 2-Ø4.5 and 2-M4. Before a bare number the dash could also mean "to", as in 2-20
    r"|(\d{1,3})\s*-\s*(?=[ØMC⌴⌵]|S?R\s*\d|\d+(?:[.,]\d+)?\s*(?:[xX×]\s*\d+(?:[.,]\d+)?\s*°|THRU|↧))"
)
COUNT_BACK = re.compile(r"\s+(\d+)\s*(?:PL|PLS|PLCS|PLACES|HOLES|OFF)\.?$", re.I)
_SINK = r"(?:⌵|C'?SINK\b|C'?SUNK\b|CSK\b|COUNTER\s?S[IU]NK\b)"
# Behind a radius, a through hole or a depth it can only be a count. Ø10 x 5 could also be 5 deep
COUNT_LAST = re.compile(r"\s*\(\s*[xX×]\s*(\d+)\s*\)$|(?:(?<=^)|(?<=\s))[xX×]\s*(\d+)$")
ONLY_COUNT = re.compile(rf"S?R\s*{N}|.*(?:\bTHRU(?:\s+ALL)?|↧\s*{N}|{_SINK}|°|FOR\s+[M#]?\d+(?:[-/]\d+)*)", re.I)
BARE_CHAMFER = re.compile(rf"({N})\s+[xX×]\s*45")  # A larger size could be 20 x 45, the two sides of a pocket
EVERY = re.compile(r"^ALL\s*-?\s*(?=Ø|S?R\s*\d|C\s*\d)", re.I)  # ALL-R0.5: how many there are is not printed
TRUE = re.compile(r"^TRUE\s+(?=S?R|Ø)", re.I)  # The real size, in a view that shows it at an angle
TYPICAL = re.compile(r"\s*\(?\bTYP\b\.?\)?$", re.I)
ONE_LIMIT = re.compile(r"\s*([+-])\s*(\d*[.,]\d+)")  # As in 20 -0.013
REFERENCE = re.compile(r"\s+REF\.?$", re.I)
# Where the hole is, not what it is
SIDE_FIRST = re.compile(r"(?<= / )(?:BACK|REAR|REVERSE)(?:\s*SIDE)?\s*(?=(?:\d+\s*[-xX×]\s*)?[⌴⌵])", re.I)
SECOND_COUNT = re.compile(r"(?<= / )(\d+)\s*[-xX×]\s*(?=[⌴⌵])")
NO_DEPTH = re.compile(r"(?<=\d)\s*↧$")
BACK_SIDE = re.compile(r"\s*[-(（]?\s*\b(?:BACK|REAR|REVERSE)(?:\s*SIDE)?\s*[)）]?$", re.I)
THICKNESS = re.compile(r"^(?:T\s*=|℄)\s*(?=[\d.,])", re.I)  # Also a size that is even about the centre line
SLOT = re.compile(rf"({N})\s*[xX×]\s*({N})\s*(?:(THRU?)|-?\s*↧\s*({N}|DEEP))", re.I)
UNIT = re.compile(r"(?<=\d)\s*mm$", re.I)
SECOND_UNIT = re.compile(rf"\s*\[{N}\]$")
SYMMETRIC = re.compile(rf"\s*±\s*({N})")
STACKED = re.compile(rf"\s*\(?\s*([+-]?)\s*({N})\s*°?\s*/\s*([+-]?)\s*({N})\s*°?\s*\)?")
# Never x: 4x10 is far more often "4 by 10" than a size 4 with fit x10
FIT = re.compile(r"\s*(?![xX])([A-Z]{1,2}|[a-z]{1,2})(\d{1,2})(?![\d.,])")
DIAMETER_WORD = re.compile(rf"(?:Ø\s*)?({N})\s*(?:(?:MAJOR|MINOR)\s+)?DIA(?:METER)?\b\.?", re.I)
THROUGH = re.compile(r"\s*(?:↧\s*)?\bTHR(?:U|OUGH)?\b(?:\s+ALL\b)?", re.I)
DEPTH = re.compile(rf"\s*(?:(?:↧|\bDEEP)\s*({N})|({N})\s*DEEP\b)\s*(MIN\b\.?)?", re.I)
BORE = re.compile(
    rf"\s*(?:⌴|C'?BORE|COUNTERBORE|SF|SPOTFACE)\s*Ø?\s*({N})\s*([+-]\s*{N}/[+-]?\s*{N}\s*)?(?:↧\s*({N}))?", re.I
)
SINKS = [
    re.compile(pattern, re.I)
    for pattern in (
        rf"\s*{_SINK}\s*Ø?\s*(?P<d>{N})(?:\s*[xX×]\s*|\s+)(?P<a>{N})\s*°",  # ⌵Ø10 x 90°
        rf"\s*{_SINK}\s*(?P<a>{N})\s*°(?:\s*[xX×]?\s*Ø\s*(?P<d>{N}))?",  # CSK 90° x Ø10
        rf"\s*(?:⌵\s*Ø?|{_SINK}\s*Ø)\s*(?P<d>{N})(?![\d.,]*\s*[xX×°])",  # ⌵Ø10
        rf"\s*Ø\s*(?P<d>{N})(?:\s*[xX×]\s*|\s+)(?P<a>{N})\s*°\s*{_SINK}",  # Ø10 x 90° CSK
        rf"\s*(?P<a>{N})\s*°\s*{_SINK}(?:\s*[xX×]?\s*Ø\s*(?P<d>{N}))?",  # 82° countersink
    )
]
# The screw that goes in. It stays in the printed text and is no size of the hole
SCREW = re.compile(rf"\s*FOR\s+(?:M\s?{N}|#\d+-\d+|\d+/\d+-\d+)(?:\s+(?:SCREWS?|BOLTS?|THREADS?)\b)?(?![\d.,])", re.I)
THREAD = re.compile(
    rf"M\s?({N})(?:\s*[xX×]\s*({N}))?(?:\s*-?\s*(\d[A-Za-z](?:\d[A-Za-z])?)(?![A-Za-z\d]))?(?:\s*-?\s*(LH)\b)?"
)
THREAD_WORDS = re.compile(r"\s*(?:FORMED\s+THREAD|THREAD|TAPPED|TAP)\b", re.I)
HARDWARE = re.compile(
    r"(?:(\d+)\s*[xX×]\s*)?(?=.*\b(?:STANDOFF|INSERT|PEM|RIVET|RIVNUT|DOWEL|SCREW|NUT|WASHER|BEARING)S?\b).*[A-Z]{3}.*",
    re.I,
)
FINISH = re.compile(rf"(R[az])\s*({N})(?:\s*([=⏊XMCRP]))?")
FINISH_BARE = re.compile(rf"({N})(?:\s*([=⏊XMCRP]))?")


def parse(text: str, boxed: bool = False, finish: bool = False) -> Fields | None:
    """The fields of a callout, or None when the text does not fit completely.

    `finish` says that the text stands in a surface finish sign.
    """
    text = " ".join(text.split())
    text = DIAMETER_WORD.sub(r"Ø\1", text, count=1)
    if UNREAD in text or not text:
        return None
    if text[0] in SIGNS:
        return _frame(text)
    if found := FINISH.fullmatch(text):
        fields: Fields = {"kind": "surface_finish", "size": found[2]}
        if found[1] == "Rz":
            fields["flags"] = ["Printed as Rz. The value is not Ra"]
        return fields | ({"lay": found[3]} if found[3] else {})
    if finish or re.fullmatch(rf"{N}\s*=", text):
        bare = FINISH_BARE.fullmatch(text)
        return {"kind": "surface_finish", "size": bare[1]} | ({"lay": bare[2]} if bare[2] else {}) if bare else None
    fields = _size(text) or {}
    if not fields:
        named = HARDWARE.fullmatch(text)
        # Without a part number it only says what the hole is for, as in "bearing (X2)"
        if not named or not re.search(r"\d", re.sub(r"\(?(?:[xX×]\s*\d+|\d+\s*[xX×])\)?$", "", text[named.end(1) :])):
            return None
        return {"kind": "hardware"} | ({"count": int(named[1])} if named[1] else {})
    if boxed:
        if fields.get("mark"):
            return None  # Boxed and bracketed at once has no meaning
        fields["mark"] = "boxed"
    return fields


def _size(text: str) -> Fields | None:
    fields: Fields = {}
    whole = re.fullmatch(r"\(([^()]*)\)", text)
    if whole:
        fields["mark"] = "bracketed"
        text = whole[1].strip()
    for pattern, name in ((TYPICAL, "typical"), (REFERENCE, "reference")):
        text, cut = pattern.subn("", text)
        if cut and name == "typical":
            fields["typical"] = True
        elif cut:
            fields["mark"] = "bracketed"
    text = SIDE_FIRST.sub("", text)
    if (second := SECOND_COUNT.search(text)) and re.match(r"Ø|(\d+)\s*[-xX×]", text):
        first = re.match(r"(\d+)\s*[-xX×]\s*", text)
        if first and first[1] != second[1]:
            return None  # Two counts for one hole
        text = SECOND_COUNT.sub("", text)
        text = text if first else f"{second[1]}x {text}"
    if NO_DEPTH.search(text):
        found_ = _size(NO_DEPTH.sub("", text))
        return (
            found_
            and found_ | {"flags": [*found_.get("flags", []), "A depth sign is printed without a depth"]} | fields
        )
    text = THICKNESS.sub("", BACK_SIDE.sub("", TRUE.sub("", EVERY.sub("", text))))
    if (found := BARE_CHAMFER.fullmatch(text)) and 0 < _value(found[1]) <= 10:
        note = "Read as a chamfer of 45°, but no degree sign is printed"
        return {"kind": "chamfer", "size": found[1], "angle": "45", "flags": [note]} | fields
    if found := COUNT_BACK.search(text):
        fields["count"] = int(found[1])
        text = text[: found.start()]
    elif found := COUNT_LAST.search(text):
        before = text[: found.start()].strip()
        if not found[1] and not ONLY_COUNT.fullmatch(before):
            return None
        fields["count"] = int(found[1] or found[2])
        text = before
    if found := COUNT_FRONT.match(text):
        if "count" in fields:
            return None
        fields["count"] = int(found[1] or found[2] or found[3])
        text = text[found.end() :]
    if fields.get("count") == 0:
        return None
    text = SECOND_UNIT.sub("", text)
    text = UNIT.sub("", text)
    for read in (_two_lines, _slot, _chamfer, _thread, _limits, _plain):
        if (more := read(text)) is not None:
            notes = [*more.get("flags", [])]
            if re.search(r"\bTHR\b", text, re.I):
                notes.append("THR is read as THRU, but it could also mean a thread")
            return more | ({"flags": notes} if notes else {}) | fields
    return None


def _two_lines(text: str) -> Fields | None:
    """A drilled hole with its thread, such as Ø3.3 THRU / M4x0.7."""
    first, mark, second = text.partition(" / ")
    if re.match(r"M\s?\d", first) and second.startswith("Ø"):
        first, second = second, first  # Some sheets print the thread first
    drill = re.fullmatch(rf"Ø\s*({N})(.*)", first)
    if not mark or not drill or not re.match(r"M\s?\d", second):
        return None
    rest: Fields = {"kind": "drill"}
    thread = _thread(second)
    if thread is None or _hole(drill[2], rest):
        return None
    if (
        rest.get("counterbore")
        or rest.get("countersink")
        or rest.get("depth")
        and "depth" not in thread
        and not thread.get("through")
    ):
        return None  # The depth of the drill is not the depth of the thread
    if "depth_upper" in rest:
        thread["flags"] = [*thread.get("flags", []), "The tolerance of the drill depth is not stored"]
    if rest.get("through") and thread.get("depth"):
        thread["flags"] = [*thread.get("flags", []), "The drilled hole goes through, the thread does not"]
    return thread | {"drill": drill[1]}


def _slot(text: str) -> Fields | None:
    """4.5 X 26.5 THRU. The data format has no place for the second size."""
    found = SLOT.fullmatch(text)
    if not found:
        return None
    note = f"Width and length of a slot. Only the first size is stored, not {found[2]}"
    fields: Fields = {"kind": "length", "size": found[1], "flags": [note]}
    if found[3]:
        fields["through"] = True
    elif found[4].upper() == "DEEP":
        fields["flags"].append("A depth sign is printed without a depth")
    else:
        fields["depth"] = found[4]
    return fields


def _chamfer(text: str) -> Fields | None:
    text = re.sub(r"(?<=\d)\s*ALL$", "", text, flags=re.I)
    # JIS and Chinese sheets: C1 is 1 x 45°
    if (short := re.fullmatch(rf"C\s*-?\s*({N})(.*)", text)) and _value(short[1]):
        chamfer: Fields = {"kind": "chamfer", "size": short[1], "angle": "45"}
        return chamfer if not _tolerance(short[2], chamfer).strip() else None
    found = re.fullmatch(rf"({N})(.*?)\s*[xX×]\s*({N})\s*°", text)
    if not found:
        return None
    fields: Fields = {"kind": "chamfer", "size": found[1], "angle": found[3]}
    return fields if not _tolerance(found[2], fields) else None


def _thread(text: str) -> Fields | None:
    found = THREAD.match(text)
    if not found:
        return None
    fields: Fields = {"kind": "thread", "size": found[1]}
    if found[2]:
        fields["pitch"] = found[2]
    if found[3]:
        fields["fit"] = found[3]
    if found[4]:
        fields["flags"] = ["Left-hand thread"]
    return fields if not _hole(THREAD_WORDS.sub("", text[found.end() :].replace(" / ", " ")), fields) else None


def _limits(text: str) -> Fields | None:
    """Two limits instead of a size: 25.02/24.98 or 24.98-25.02."""
    found = re.fullmatch(rf"(Ø|R)?\s*({N})\s*(/|-)\s*(?:Ø|R)?\s*({N})", text)
    if not found:
        return None
    if found[3] == "/" and found[2].isdigit() and found[4].isdigit():
        return None  # 15/16 is a fraction
    one, two = _value(found[2]), _value(found[4])
    if one == two or not Decimal("0.9") < min(one, two) / max(one, two):
        return None
    upper, lower = (found[2], found[4]) if one > two else (found[4], found[2])
    kind = {"Ø": "diameter", "R": "radius", None: "length"}[found[1]]
    return {"kind": kind, "limits": {"upper": upper, "lower": lower}}


def _plain(text: str) -> Fields | None:
    found = re.match(rf"(SØ|SR|Ø|R|□)?\s*({N})\s*(°)?", text)
    if not found:
        return None
    sign, size, degree = found.groups()
    kind = {"SØ": "diameter", "Ø": "diameter", "SR": "radius", "R": "radius"}.get(sign, "angle" if degree else "length")
    if degree and sign:
        return None
    fields: Fields = {"kind": kind, "size": size}
    if sign == "□":
        fields["flags"] = ["The sign □ means a square. The other side has the same size"]
    rest = text[found.end() :]
    if not degree and (fit := FIT.match(rest)):
        fields["fit"] = fit[1] + fit[2]
        rest = rest[fit.end() :]
    rest = _tolerance(rest, fields)
    if "upper" not in fields and not degree and (one := ONE_LIMIT.fullmatch(rest)):
        if _value(one[2]) < _value(size) / 4:
            note = (
                f"Only one limit is printed: {one[1]}{one[2]}. The other is probably 0, and no limits were calculated"
            )
            fields["flags"] = [*fields.get("flags", []), note]
            rest = ""
    elif screw := SCREW.fullmatch(rest):
        rest = rest[screw.end() :]
    if "upper" in fields and degree:
        rest = rest.strip().removeprefix("°")
    if kind == "diameter":
        if "upper" not in fields and (through := THROUGH.match(rest)):  # Ø9 THRU +0.2/0. The tolerance is for the hole
            rest = through[0] + _tolerance(rest[through.end() :], fields)
        rest = _hole(rest, fields)
    elif kind == "length" and THROUGH.fullmatch(rest):
        fields["through"] = True
        fields["flags"] = [*fields.get("flags", []), "THRU is printed, but no diameter sign"]
        rest = ""
    elif kind == "length" and (deep := re.fullmatch(rf"\s*↧\s*({N})\s*", rest)):
        fields["depth"] = deep[1]
        fields["flags"] = [*fields.get("flags", []), "A depth is printed, but no diameter sign"]
        rest = ""
    return fields if not rest.strip() else None


def _tolerance(text: str, fields: Fields) -> str:
    """Moves a tolerance into the fields. Returns the text behind it."""
    if found := SYMMETRIC.match(text):
        fields["upper"], fields["lower"] = "+" + found[1], "-" + found[1]
        return text[found.end() :]
    if found := STACKED.match(text):
        values = [(found[1], found[2]), (found[3], found[4])]
        if any(not sign and _value(number) for sign, number in values):
            return text  # A limit without a sign is no tolerance
        fields["upper"], fields["lower"] = (sign + number for sign, number in values)
        if _value(found[2]) * (-1 if found[1] == "-" else 1) < _value(found[4]) * (-1 if found[3] == "-" else 1):
            fields["flags"] = ["The upper limit is below the lower limit"]
        return text[found.end() :]
    return text


def _hole(text: str, fields: Fields) -> str:
    """Moves what is printed behind a hole into the fields. Returns what is left."""
    while text.strip():
        text = text.strip().removeprefix("/").strip()
        if found := THROUGH.match(text):
            if fields.get("through") or fields.get("depth"):
                return text
            fields["through"] = True
        elif found := BORE.match(text):
            if "counterbore" in fields:
                return text
            fields["counterbore"] = {"diameter": found[1]} | ({"depth": found[3]} if found[3] else {})
            if found[2]:
                note = f"The tolerance of the counterbore is not stored: {found[2].strip()}"
                fields["flags"] = [*fields.get("flags", []), note]
        elif found := next((m for sink in SINKS if (m := sink.match(text))), None):
            if "countersink" in fields:
                return text
            printed = found.groupdict()
            sizes = {"diameter": printed.get("d"), "angle": printed.get("a")}
            fields["countersink"] = {name: size for name, size in sizes.items() if size}
        elif found := SCREW.match(text):
            pass
        elif (found := DEPTH.match(text)) and not fields.keys() & {"counterbore", "countersink"}:
            if fields.get("depth") or fields.get("through"):
                return text
            fields["depth"] = found[1] or found[2]
            if found[3]:
                fields["depth_minimum"] = True
            limits: Fields = {}
            behind = _tolerance(text[found.end() :], limits)
            if limits:
                if fields["kind"] == "diameter" and not fields.keys() & {"upper", "fit"}:
                    return text  # It could also be the tolerance of the hole
                fields["depth_upper"], fields["depth_lower"] = limits["upper"], limits["lower"]
                if "flags" in limits:
                    fields["flags"] = [*fields.get("flags", []), *limits["flags"]]
                text = behind
                continue
        else:
            return text
        text = text[found.end() :]
    return ""


def _frame(text: str) -> Fields | None:
    found = re.fullmatch(rf"(.)\s*(Ø)?\s*({N})\s*([{MODIFIERS}]*)((?:\s*[A-Z](?:-[A-Z])?\s*[{MODIFIERS}]*)*)", text)
    if not found or len(re.findall(r"[A-Z](?:-[A-Z])?", found[5])) > 3:
        return None
    fields: Fields = {"kind": "gdt", "characteristic": SIGNS[found[1]], "size": found[3], "datums": []}
    if found[2]:
        fields["diameter_zone"] = True
    modifiers = [{"sign": sign, "on": "tolerance"} for sign in found[4]]
    for datum, signs in re.findall(rf"([A-Z](?:-[A-Z])?)\s*([{MODIFIERS}]*)", found[5]):
        fields["datums"].append(datum)
        modifiers += [{"sign": sign, "on": datum} for sign in signs]
    return fields | ({"modifiers": modifiers} if modifiers else {})


def _value(number: str) -> Decimal:
    return Decimal(number.replace(",", "."))
