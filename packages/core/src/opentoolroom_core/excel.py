# SPDX-License-Identifier: Apache-2.0
"""Writes a DrawingDoc as an Excel workbook with four sheets."""

import re
from collections.abc import Iterable, Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .characters import UNREAD

COLUMNS = (
    ("No.", 6), ("Page", 6), ("Callout as printed", 34), ("Kind", 20), ("Count", 7), ("Size", 10), ("Upper", 9),
    ("Lower", 9), ("Fit", 7), ("Low limit", 11), ("High limit", 11), ("Tolerance from", 20), ("What to check", 60),
)  # fmt: skip
HEAD = PatternFill("solid", fgColor="1F3A5F")
LOOK = PatternFill("solid", fgColor="FFF2CC")
UNWRITABLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")  # Not allowed in the file format
MARKS = {"boxed": "exact", "bracketed": "reference"}
MUST_CHECK = "An engineer must check these values before use."


def write_excel(drawing: dict[str, Any], path: Path) -> None:
    book = Workbook()
    values = book.active
    values.title = "Values"
    _table(values, COLUMNS, (_value_row(i, c) for i, c in enumerate(drawing["callouts"], 1)))
    for number, callout in enumerate(drawing["callouts"], 2):
        if callout.get("flags"):
            for cell in values[number]:
                cell.fill = LOOK
    _table(
        book.create_sheet("Not read"),
        (("No.", 6), ("Page", 6), ("From left, mm", 14), ("From top, mm", 14), ("Why", 80)),
        ((i, p["page"], _mm(p["box"][0]), _mm(p["box"][1]), p["reason"]) for i, p in enumerate(drawing["not_read"], 1)),
    )
    title = [(name.replace("_", " ").capitalize(), text) for name, text in drawing["title_block"].items()]
    datums = [("Datums", ", ".join(drawing["datums"]))] if drawing.get("datums") else []
    notes = [("Note", note) for note in drawing.get("notes", [])]
    _table(book.create_sheet("Title block and notes"), (("What", 20), ("As printed", 100)), title + datums + notes)
    _table(book.create_sheet("About this file"), (("What", 20), ("Details", 100)), _about(drawing))
    book.save(path)


def _value_row(number: int, callout: dict[str, Any]) -> tuple[Any, ...]:
    kind = callout["kind"]
    name = f"GD&T {callout['characteristic']}" if kind == "gdt" else kind
    if "mark" in callout:
        name += f", {MARKS[callout['mark']]}"  # Says why a basic or reference size has no limits
    checks = callout.get("checks", {})
    return (
        number,
        callout["page"],
        callout["text"],
        name.replace("_", " "),
        callout.get("count"),
        callout.get("size"),
        callout.get("upper"),
        callout.get("lower"),
        callout.get("fit"),
        Decimal(checks["low"]) if checks else None,
        Decimal(checks["high"]) if checks else None,
        checks.get("from"),
        ". ".join(callout.get("flags", [])) or None,
    )


def _about(drawing: dict[str, Any]) -> list[tuple[str, str]]:
    flagged = sum(bool(c.get("flags")) for c in drawing["callouts"])
    reader = drawing.get("reader", {})
    return [
        ("Important", MUST_CHECK),
        ("Drawing", drawing["source"]["file"]),
        ("Unit", drawing["unit"]),
        ("Values read", str(len(drawing["callouts"]))),
        ("Need a look", f"{flagged}. They are yellow in the sheet Values"),
        ("Places not read", str(len(drawing["not_read"]))),
        *(("Remark", remark) for remark in drawing.get("remarks", [])),
        ("Printed values", "Callout, size, upper, lower and fit are text, exactly as printed. 25.0 stays 25.0"),
        ("Calculated values", "Low limit and high limit are numbers. Tolerance from says where they come from"),
        ("Read by", f"{reader.get('name', '')} {reader.get('version', '')}, without AI"),
        ("File fingerprint", f"SHA-256 {drawing['source'].get('sha256', '')}"),
    ]


def _table(sheet: Any, columns: Sequence[tuple[str, int]], rows: Iterable[Sequence[Any]]) -> None:
    for number, row in enumerate([[name for name, _ in columns], *rows], 1):
        for column, value in enumerate(row, 1):
            if value is None:
                continue
            cell = sheet.cell(number, column)
            if isinstance(value, str):
                # Text from a drawing must never run as a formula, also not after someone edits the cell
                cell.value = UNWRITABLE.sub(UNREAD, value)
                cell.data_type = "s"
                cell.number_format = "@"
                cell.quotePrefix = value[:1] in "=+-@"
            else:
                cell.value = value
                if isinstance(value, Decimal):
                    places = max(0, -int(value.as_tuple().exponent))
                    cell.number_format = "0." + "0" * places if places else "0"
            # Space on both sides, because page 1 beside callout 9 would read as 19
            text = isinstance(value, str)
            cell.alignment = Alignment(
                horizontal="left" if text else "center",
                vertical="top",
                indent=1 if text else 0,
                wrap_text=text and columns[column - 1][1] > 30,
            )
    for column, (_, width) in enumerate(columns, 1):
        sheet.column_dimensions[get_column_letter(column)].width = width
        head = sheet.cell(1, column)
        head.font, head.fill = Font(bold=True, color="FFFFFF"), HEAD
    sheet.freeze_panes = "A2"
    if sheet.max_row > 1:
        sheet.auto_filter.ref = sheet.dimensions
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.print_title_rows = "1:1"


def _mm(points: float) -> Decimal:
    return Decimal(str(round(points / 72 * 25.4, 1)))
