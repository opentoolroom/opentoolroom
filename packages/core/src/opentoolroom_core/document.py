# SPDX-License-Identifier: Apache-2.0
"""Puts the pages of one file together as a DrawingDoc record."""

import hashlib
import re
from collections import Counter
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path
from typing import Any

from .characters import NUMBER
from .open_file import Limits, PageText, read_pages
from .outlines import REASON

EXPECTED = ("title", "number", "revision", "material", "projection")  # An empty cell must not pass unseen
FORMAT_VERSION = "0.1.1"


def read_document(path: str | Path, limits: Limits | None = None) -> dict[str, Any]:
    """Reads a drawing. The result follows specs/drawing-doc.schema.json."""
    path = Path(path)
    pages = read_pages(path, limits)
    unit, remarks, doubt = _unit(pages)
    title_block: dict[str, str] = {}
    callouts: list[dict[str, Any]] = []
    not_read: list[dict[str, Any]] = []
    for page in pages:
        for name, value in page.title_block.items():
            known = title_block.setdefault(name, value)
            if known != value:
                remarks.append(f"Page {page.page} prints another {name.replace('_', ' ')}: {value}")
        for callout in page.callouts:
            if doubt and callout["kind"] in ("length", "diameter", "radius", "chamfer"):
                callout = callout | {"flags": [*callout.get("flags", []), doubt]}
            callouts.append({"id": f"{path.stem}-{len(callouts) + 1:03}", "page": page.page, **callout})
        not_read += [{"page": page.page, **place} for place in page.not_read]
        if page.problem:
            whole = [0, 0, round(page.width, 1), round(page.height, 1)]
            not_read.append({"page": page.page, "box": whole, "reason": page.problem})
    if missing := [name for name in EXPECTED if name not in title_block]:
        remarks.append(f"Not read from the title block: {', '.join(missing)}. Look on the sheet")
    outlined = sorted({place["page"] for place in not_read if place["reason"] == REASON})
    if outlined:
        remarks.append(
            f"Some text on page {', '.join(map(str, outlined))} is drawn as shapes and was not read. "
            "It can hold GD&T frames, tolerances and notes"
        )
    for reason in ("item number", "name of a hole or point"):
        names = [n["text"] for page in pages for n in page.left_out if n["reason"] == reason]
        if names:
            remarks.append(f"Not taken as sizes, because each looks like the {reason}: {', '.join(names)}")
    return {
        "format": "opentoolroom.drawing_doc",
        "format_version": FORMAT_VERSION,
        "id": path.stem,
        "source": {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()},
        "reader": {"name": "opentoolroom-core", "version": version("opentoolroom-core")},
        "unit": unit,
        "pages": [{"page": p.page, "width": round(p.width, 2), "height": round(p.height, 2)} for p in pages],
        "title_block": title_block,
        "notes": [note for page in pages for note in page.notes],
        "datums": sorted({letter for page in pages for letter in page.datums}),
        "remarks": remarks,
        "callouts": callouts,
        "not_read": not_read,
    }


def _unit(pages: list[PageText]) -> tuple[str, list[str], str]:
    """The unit of the sizes, remarks about it, and a flag for each size when the sheet contradicts itself."""
    texts = [g.text for page in pages for g in page.groups]
    found: Counter[str] = Counter()
    for text in texts:
        # Some fonts leave gaps inside a word, as in M ILLIM ETERS
        if re.search(r"DIMENSIONSAREIN(?:MM|MILLIMET)", "".join(text.split()), re.I):
            found["mm"] += 1
        elif re.search(r"\b(?:IN|ARE|UNITS?:?)\s+(?:IN\s+)?(?:MM|MILLIMET)", text, re.I) or "2768" in text:
            found["mm"] += 1
        if re.search(r"\b(?:IN|ARE|UNITS?:?)\s+(?:IN\s+)?INCH", text, re.I):
            found["inch"] += 1
    main = _main_unit(texts)
    other = "inch" if main == "mm" else "mm"
    if main and found[other]:
        remark = (
            f"The sheet names mm and inch. It says {other}, but the numbers in brackets show that sizes are in {main}"
        )
        return main, [f"{remark}. Check the unit"], f"Taken as {main}, but the sheet says {other}"
    if main:
        return main, [], ""
    if len(found) == 1:
        return next(iter(found)), [], ""
    if found:
        return "mm", ["The sheet names mm and inch. All values are taken as mm. Check the unit"], ""
    return "mm", ["No unit is printed. All values are taken as mm. Check the unit"], ""


def _main_unit(texts: list[str]) -> str:
    """The unit in front, on sheets that print each size twice, such as 20.04 [.789]. One inch is 25.4 mm."""
    votes: Counter[str] = Counter()
    for text in texts:
        for one, two in re.findall(rf"({NUMBER})\s*\[[^\d.,]?({NUMBER})\]", text):
            first, second = (Decimal(n.replace(",", ".")) for n in (one, two))
            if not first or not second:
                continue
            # Both numbers are rounded, so small sizes are a little off
            if Decimal("24.4") < first / second < Decimal("26.4"):
                votes["mm"] += 1
            elif Decimal("24.4") < second / first < Decimal("26.4"):
                votes["inch"] += 1
    return next(iter(votes)) if len(votes) == 1 and votes.total() >= 2 else ""
