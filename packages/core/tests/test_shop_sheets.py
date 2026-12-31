# SPDX-License-Identifier: Apache-2.0
"""Ways of printing that are common on the sheets of machine shops."""

import json
from pathlib import Path

import pytest
from reportlab.lib.colors import white
from reportlab.pdfgen.canvas import Canvas

from opentoolroom_core import reader_process
from opentoolroom_core.characters import UNREAD, _letter
from opentoolroom_core.doubts import FINISH

from .test_page import read, size, values

__all__ = ["read"]  # The fixture


def flags(doc, text):
    return " ".join(f for c in doc["callouts"] if c["text"] == text for f in c.get("flags", []))


def finish_sign(c: Canvas, x: float, y: float, up: int) -> None:
    """Two lines of 60° that meet at x, y."""
    c.line(x, y, x - 6, y + up * 10.4)
    c.line(x, y, x + 12, y + up * 20.8)


@pytest.mark.parametrize("up, y", [(1, 294), (-1, 325)])
def test_a_finish_sign_under_or_over_its_number(read, up, y):
    def draw(c):
        finish_sign(c, 308, y, up)
        c.drawString(300, 300, "1.6")

    found = read(draw)["callouts"][0]
    assert (found["kind"], found["flags"]) == ("surface_finish", [FINISH])


@pytest.mark.parametrize("words", ["OTHER SURFACES", "ALL"])
def test_words_before_a_finish_sign_leave_no_doubt(read, words):
    def draw(c):
        c.drawRightString(290, 296, words)
        finish_sign(c, 308, 294, 1)
        c.drawString(300, 300, "1.6")
        size(c, 100, 100, "25")

    doc = read(draw)
    assert not flags(doc, "1.6")
    assert doc["not_read"] == []


def test_a_white_shape_behind_a_text_is_no_box(read):
    def draw(c):
        c.setFillColor(white)
        c.rect(298, 296, 40, 17, stroke=0, fill=1)
        c.setFillGray(0)
        size(c, 300, 300, "25.0")

    assert "mark" not in read(draw)["callouts"][0]


def test_parts_of_one_callout_with_wide_gaps(read):
    def draw(c):
        c.drawString(100, 300, "2-")
        c.drawString(121, 300, "Ø 4.5 THRU")
        c.drawString(300, 300, "T=")
        c.drawString(324, 300, "3.0")
        c.line(290, 296, 350, 296)

    assert values(read(draw)) == ["2- Ø 4.5 THRU", "T= 3.0"]


def test_thru_behind_two_tolerances_over_each_other(read):
    def draw(c):
        c.drawString(100, 300, "Ø5.0 H7")
        c.drawString(150, 306, "+0.012")
        c.drawString(154, 294, "0.000")
        c.drawString(190, 300, "THRU")
        c.drawString(400, 300, "Ø4.0 H7")
        c.drawString(450, 312, "+0.012")
        c.drawString(454, 300, "0.000THRU")

    found = read(draw)["callouts"]
    assert sorted(f["size"] for f in found) == ["4.0", "5.0"]
    assert all((f["upper"], f["lower"], f["through"]) == ("+0.012", "0.000", True) for f in found)


def test_a_thread_over_its_drill_is_one_callout(read):
    def draw(c):
        c.drawString(100, 314, "M4 - 6H THRU")
        c.drawString(100, 300, "Ø3.3 THRU")
        c.drawString(300, 314, "M4 THRU")  # The hole below is larger, so it is another one
        c.drawString(300, 300, "Ø5.0 THRU")

    assert values(read(draw)) == ["M4 - 6H THRU / Ø3.3 THRU", "M4 THRU", "Ø5.0 THRU"]


def test_words_below_a_hole_are_named(read):
    def draw(c):
        c.drawString(100, 314, "M3 - 6H THRU")
        c.drawString(100, 300, "INSERT A SLEEVE")

    doc = read(draw)
    assert (doc["callouts"][0]["kind"], doc["callouts"][0]["size"]) == ("thread", "3")
    assert "INSERT A SLEEVE" in doc["callouts"][0]["flags"][0]


def test_the_end_of_a_sentence_is_no_size(read):
    def draw(c):
        c.drawString(100, 114, "Unless otherwise specified, chamfer sharp edges")
        c.drawString(100, 100, "C0.5.")
        size(c, 300, 300, "25")

    assert values(read(draw)) == ["25"]


def test_a_count_further_away_is_flagged(read):
    def draw(c):
        c.drawString(100, 300, "2X")
        size(c, 135, 300, "10.2")

    assert "2X" in flags(read(draw), "10.2")


def test_the_length_of_a_weld_is_flagged(read):
    def draw(c):
        c.drawString(100, 300, "z2")
        size(c, 150, 300, "50")

    assert "z2" in flags(read(draw), "50")


@pytest.mark.parametrize("upper, lower", [("9.8", "9.5"), ("6.5", "9.5")])
def test_two_numbers_alone_over_each_other_could_be_limits(read, upper, lower):
    def draw(c):
        c.drawString(300, 311, upper)
        c.drawString(300, 300, lower)
        c.line(322, 307, 360, 307)

    assert "two limits" in flags(read(draw), upper)


def test_a_row_of_sizes_is_no_pair_of_limits(read):
    def draw(c):
        for y, text in ((300, "0.0"), (311, "5.0"), (322, "12.0")):
            c.drawRightString(300, y, text)
            c.line(304, y + 4, 360, y + 4)

    assert "two limits" not in flags(read(draw), "5.0")


def test_a_sheet_whose_sizes_are_lines_says_so(read):
    def draw(c):
        c.drawString(300, 300, "PART")
        for i in range(120):
            c.line(100 + i, 100, 103 + i, 105)

    assert any("may be drawn as lines" in n["reason"] for n in read(draw)["not_read"])


def test_black_quarters_of_a_circle_are_no_letters(read):
    def draw(c):
        size(c, 300, 300, "25")
        for x in (100, 200):
            c.wedge(x, 100, x + 20, 120, 0, 90, stroke=0, fill=1)
            c.wedge(x, 100, x + 20, 120, 180, 90, stroke=0, fill=1)

    assert read(draw)["not_read"] == []


def test_zone_numbers_inside_a_wide_border(read):
    def draw(c):
        size(c, 300, 300, "25")
        for i in range(5):
            c.drawString(100 + 150 * i, 550, str(i + 1))

    assert values(read(draw)) == ["25"]


def test_letters_that_kompas_writes_as_one_number():
    assert _letter(0xD09C, "GOSTTypeA") == "М"
    assert _letter(0xD09C, "Batang") == "\ud09c"
    assert _letter(0xE28496, "GOSTTypeA") == "№"
    assert _letter(0xE28496, "Arial") == UNREAD


def test_a_mistake_in_the_reader_is_named_as_one(tmp_path: Path, monkeypatch, capsys):
    file = tmp_path / "part.pdf"
    canvas = Canvas(str(file))
    canvas.drawString(100, 100, "25")
    canvas.save()

    def fail(*_):
        raise ValueError

    monkeypatch.setattr(reader_process, "read_page", fail)
    reader_process.read(str(file), {"pages": 5, "page_side": 14400})
    first, last = map(json.loads, capsys.readouterr().out.splitlines())
    assert "mistake of its own (ValueError)" in first["problem"]
    assert last == {"done": True}


@pytest.mark.parametrize("first, count", [("2- Ø3.4 THRU", 2), ("Ø3.4 THRU", None)])
def test_the_side_of_a_counterbore_in_front_of_it(read, first, count):
    def draw(c):
        c.drawString(140, 314, first)
        c.drawString(100, 300, "BACK SIDE CBORE Ø6.0 DEEP 10.0")

    doc = read(draw)
    assert doc["callouts"][0].get("count") == count
    assert doc["callouts"][0].get("counterbore") or doc["callouts"][0]["flags"]


def test_words_in_front_of_a_chamfer(read):
    def draw(c):
        c.drawString(100, 300, "SHARP EDGES C0.5")
        c.drawString(300, 300, "3 VIEWS")

    doc = read(draw)
    assert [(f["kind"], f["size"]) for f in doc["callouts"]] == [("chamfer", "0.5")]
    assert "SHARP EDGES" in doc["callouts"][0]["flags"][0]


def test_two_holes_on_two_lines_are_flagged(read):
    def draw(c):
        c.drawString(100, 314, "Ø6.6 THRU")
        c.drawString(100, 300, "Ø3.4 THRU")

    assert all("next line" in " ".join(f["flags"]) for f in read(draw)["callouts"])


def test_a_centre_line_behind_a_number_is_no_minus(read):
    def draw(c):
        size(c, 100, 300, "20.0")
        c.line(125, 304, 130, 304)
        c.line(134, 304, 160, 304)

    assert values(read(draw)) == ["20.0"]


def test_two_lines_in_one_box(read):
    def draw(c):
        c.rect(95, 294, 90, 34)
        c.drawString(100, 314, "Ø11.0 THRU")
        c.drawString(100, 300, "CBORE Ø18.0")

    assert read(draw)["callouts"][0].get("counterbore") == {"diameter": "18.0"}


@pytest.mark.parametrize("words", ["THR", "ABC", "FAR END"])
def test_words_some_way_behind_a_hole_are_never_lost(read, words):
    def draw(c):
        c.drawString(100, 300, "2-M4")
        c.drawString(140, 300, words)

    (thread,) = read(draw)["callouts"]
    assert words in " ".join(thread["flags"])
