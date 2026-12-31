# SPDX-License-Identifier: Apache-2.0
"""Adds calculated limits and flags to a DrawingDoc. What is printed is never changed."""

import copy
import re
from collections.abc import Iterator
from dataclasses import replace
from decimal import Decimal
from typing import Any

from .fits import fit_limits
from .general_tolerance import GeneralTolerance, read_general_tolerance
from .tables import table

Callout = dict[str, Any]

ONE_LIMIT = re.compile(r"\d\s*[+-]\s*\d*[.,]\d+$")  # As in 20 -0.013. It is not the general tolerance
LENGTHS = {"length", "diameter", "radius", "chamfer"}
SINK_ANGLES = {Decimal(a) for a in (60, 75, 82, 90, 100, 110, 120)}  # Screws, rivets and deburring
FORM = {"straightness", "flatness", "circularity", "cylindricity"}  # ISO 1101: these take no datum
NEEDS_DATUM = {
    "angularity", "perpendicularity", "parallelism", "concentricity", "symmetry", "circular_runout", "total_runout",
}  # fmt: skip


def check_drawing(drawing: dict[str, Any]) -> dict[str, Any]:
    """A copy of the drawing with `checks` for each limit that is known, and a flag for each doubt."""
    drawing = copy.deepcopy(drawing)
    remarks = drawing.setdefault("remarks", [])
    metric = drawing["unit"] == "mm"
    printed = drawing["title_block"].get("general_tolerance", "")
    general = read_general_tolerance(printed)
    if general and not general.iso_class and not general.problem and any("names mm and inch" in r for r in remarks):
        # An unused title block template often gives inch tolerances on a drawing in mm
        general = replace(general, problem="The sheet names mm and inch. The unit of the tolerance is not certain")
    by_length = general is not None and bool(general.iso_class or general.single is not None or general.by_places)
    if general and general.problem:
        remarks.append(f"No limits were calculated from the general tolerance. {general.problem}")
    if not metric:
        remarks.append("Fits, threads and ISO 2768 are checked only on drawings in mm")
    bare, angles = 0, 0
    for callout in drawing["callouts"]:
        flags: list[str] = []
        kind = callout["kind"]
        if kind == "gdt":
            flags += _datum_flags(callout, set(drawing.get("datums", [])))
        elif kind == "thread" and metric:
            flags += _thread_flags(callout)
        elif "limits" in callout:
            _set(callout, _number(callout["limits"]["lower"]), _number(callout["limits"]["upper"]), "Printed")
        elif kind in LENGTHS or kind == "angle":
            flags += _printed(callout, metric)
            open_end = "upper" not in callout and ONE_LIMIT.search(callout.get("text", ""))
            zero = _number(callout["size"]) == 0  # The line that a row of sizes starts from
            plain = not callout.get("mark") and "fit" not in callout and not open_end and not zero
            if "checks" not in callout and plain:
                if kind == "angle":
                    turn = general.for_angle(_places(callout["size"])) if general and not general.problem else None
                    if general and turn is not None:
                        size = _number(callout["size"])
                        _set(callout, size - turn, size + turn, general.source)
                    else:
                        angles += 1
                elif general and by_length and not general.problem and (metric or not general.iso_class):
                    flags += _general(callout, general)
                else:
                    bare += 1
        flags += _hole_flags(callout)
        if flags:
            callout["flags"] = [*callout.get("flags", []), *flags]
    if bare and not (general and general.problem):
        sizes = "size has" if bare == 1 else "sizes have"
        reason = "no general tolerance was read. Look for one on the sheet"
        if printed and not general:
            reason = f"this program has no table for the general tolerance on the sheet: {printed}"
        remarks.append(f"{bare} {sizes} no tolerance, and {reason}")
    if angles and general and general.iso_class:
        remarks.append(
            f"{angles} {'angle takes' if angles == 1 else 'angles take'} the general tolerance {general.source}. "
            "It depends on the length of the shorter side, so no limits were calculated"
        )
    return drawing


def _hole_flags(callout: Callout) -> Iterator[str]:
    """A counterbore or countersink is always wider than its hole."""
    if callout["kind"] not in ("diameter", "thread") or "size" not in callout:
        return
    size = _number(callout["size"])
    for name in ("counterbore", "countersink"):
        wide = callout.get(name, {}).get("diameter")
        if wide and _number(wide) <= size:
            yield f"The {name} of {wide} is not larger than the hole"
    angle = callout.get("countersink", {}).get("angle")
    if angle and _number(angle) not in SINK_ANGLES:
        yield f"{angle}° is no usual angle for a countersink"


def _printed(callout: Callout, metric: bool) -> Iterator[str]:
    size = _number(callout["size"])
    printed = None
    if "upper" in callout:
        printed = _number(callout["lower"]), _number(callout["upper"])
        _set(callout, size + printed[0], size + printed[1], "Printed")
        if callout["kind"] != "angle" and (size + printed[0] <= 0 or abs(printed[1] - printed[0]) > size / 2):
            yield "The tolerance is very large for this size"
    if "fit" in callout:
        if not metric:
            yield "The fit was not checked, because the drawing is not in mm"
            return
        limits = fit_limits(size, callout["fit"])
        if limits is None:
            yield f"The fit {callout['fit']} is not in the tables of this program for this size"
        elif printed is None:
            _set(callout, size + limits[0], size + limits[1], f"ISO 286-1 {callout['fit']}", Decimal("0.001"))
        elif limits != printed:
            yield f"The printed limits are not those of {callout['fit']} in ISO 286-1"


def _general(callout: Callout, general: GeneralTolerance) -> Iterator[str]:
    size = _number(callout["size"])
    edge = callout["kind"] in ("radius", "chamfer")
    value = general.for_length(size, _places(callout["size"]), edge)
    if value is None:
        yield f"{general.source} gives no tolerance for this size"
        return
    if callout["kind"] == "diameter" and general.holes not in (None, value):
        yield f"The sheet gives ±{general.holes} for screw holes and ±{value} for other sizes. Which one applies?"
        return
    _set(callout, size - value, size + value, general.source)
    if edge and general.iso_class and not general.edition:
        yield "ISO 2768 is printed without a year. The 1989 values are used, and a newer edition may have none for this"


def _thread_flags(callout: Callout) -> Iterator[str]:
    size = _number(callout["size"])
    rows = table("iso261_1998_threads")
    row = next((r for r in rows if Decimal(r["size_mm"]) == size), None)
    if row is None:
        largest = Decimal(rows[-1]["size_mm"])
        yield (
            f"M{callout['size']} was not checked. The table ends at M{largest}"
            if size > largest
            else (f"M{callout['size']} is no thread size of ISO 261")
        )
    elif "pitch" in callout:
        known = [Decimal(p) for p in f"{row['coarse']} {row['fine']}".split()]
        if _number(callout["pitch"]) not in known:
            yield f"{callout['pitch']} is no pitch of ISO 261 for M{callout['size']}"
    elif not row["coarse"]:
        yield f"M{callout['size']} has no coarse pitch, so the pitch must be printed"


def _datum_flags(callout: Callout, marked: set[str]) -> Iterator[str]:
    letters = [letter for datum in callout["datums"] for letter in datum.split("-")]
    missing = [letter for letter in letters if letter not in marked]
    if missing:
        yield f"Datum {', '.join(missing)} is not marked on the sheet"
    name = callout["characteristic"].replace("_", " ")
    if letters and callout["characteristic"] in FORM:
        yield f"{name.capitalize()} takes no datum, but one is printed"
    if not letters and callout["characteristic"] in NEEDS_DATUM:
        yield f"{name.capitalize()} needs a datum, and none was read"


def _set(callout: Callout, low: Decimal, high: Decimal, source: str, step: Decimal | None = None) -> None:
    if step:
        low, high = (v if v.normalize() != v.quantize(step) else v.quantize(step) for v in (low, high))
    callout["checks"] = {"low": f"{low:f}", "high": f"{high:f}", "from": source}


def _places(size: str) -> int:
    return len(re.sub(r"^\d*[.,]?", "", size))


def _number(text: str) -> Decimal:
    return Decimal(text.replace(",", "."))
