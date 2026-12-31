# SPDX-License-Identifier: Apache-2.0
"""Each check has a drawing that triggers it and one that does not (S1.11)."""

from collections.abc import Callable
from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

from opentoolroom_core import read_document
from opentoolroom_packs import check_drawing


@pytest.fixture
def flags(tmp_path: Path) -> Callable[..., list[str]]:
    def run(*lines: str, note: str = "") -> list[str]:
        file = tmp_path / "part.pdf"
        canvas = Canvas(str(file), pagesize=(842, 595))
        canvas.setFont("Helvetica", 12)
        for i, line in enumerate(lines):
            canvas.drawString(100, 400 - 14 * i, line)
        canvas.drawString(400, 100, "ALL DIMENSIONS ARE IN MM")
        canvas.drawString(400, 60, note)
        canvas.save()
        drawing = check_drawing(read_document(file))
        assert len(drawing["callouts"]) == 1, drawing["not_read"]
        return drawing["callouts"][0].get("flags", [])

    return run


BEND = "FLAT PATTERN"


@pytest.mark.parametrize(
    ("wrong", "right", "note", "says"),
    [
        (("Ø5 THRU CBORE Ø4",), ("Ø5 THRU CBORE Ø9",), "", "The counterbore of 4 is not larger than the hole"),
        (("Ø5 THRU", "CSK Ø4 X 90°"), ("Ø5 THRU", "CSK Ø10 X 90°"), "", "The countersink of 4 is not larger"),
        (("Ø5 THRU", "CSK Ø10 X 30°"), ("Ø5 THRU", "82° CSK"), "", "30° is no usual angle"),
        (("Ø3.9 THRU", "M4x0.7 THRU"), ("Ø3.3 THRU", "M4x0.7 THRU"), "", "The drill of 3.9 does not fit M4x0.7"),
        (("Ø3.0 THRU", "M4x0.7 THRU"), ("Ø3.7 THRU", "M4x0.7 THRU"), "", "About 3.3 is usual"),
        (("M4x0.7 80 DEEP",), ("M4x0.7 8 DEEP",), "", "more than 4 times as deep"),
        (("Ø5 3 DEEP",), ("Ø5 THRU",), BEND, "unusual in sheet metal"),
    ],
)  # fmt: skip
def test_checks(flags, wrong, right, note, says):
    assert any(says in flag for flag in flags(*wrong, note=note))
    assert flags(*right, note=note) == []


def test_a_depth_is_normal_in_a_milled_part(flags):
    assert flags("Ø5 3 DEEP") == []


@pytest.mark.parametrize(
    "note", ["UP 90° R 1.2", "K-Factor = 0,47", "FLAT PATTERN", "SHEET METAL PART", "BEND RADIUS 2"]
)
def test_sheet_metal_is_known_by_its_notes(note):
    empty = {"unit": "mm", "title_block": {}, "callouts": [], "notes": [note]}
    assert "Checked as sheet metal" in check_drawing(empty)["remarks"][-1]


@pytest.mark.parametrize("note", ["SHEET 1 OF 1", "DO NOT BEND", "Break up 3 edges", "Paint the sheet"])
def test_other_words_do_not_make_sheet_metal(note):
    empty = {"unit": "mm", "title_block": {}, "callouts": [], "notes": [note]}
    assert not check_drawing(empty)["remarks"]
