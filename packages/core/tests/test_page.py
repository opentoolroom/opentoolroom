# SPDX-License-Identifier: Apache-2.0
"""Whole pages: what becomes a value, and what must not."""

import json
import time
from collections.abc import Callable
from pathlib import Path

import jsonschema
import pypdfium2 as pdfium
import pytest
from reportlab.pdfgen.canvas import Canvas

from opentoolroom_core import read_document
from opentoolroom_core.characters import PageView, read_characters
from opentoolroom_core.coverage import LOST
from opentoolroom_core.open_file import Limits, read_pages
from opentoolroom_core.page import read_page, report_lost
from opentoolroom_core.shapes import read_strokes

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = json.loads((ROOT / "specs" / "drawing-doc.schema.json").read_text(encoding="utf-8"))


@pytest.fixture
def read(tmp_path: Path) -> Callable[..., dict]:
    def run(draw: Callable[[Canvas], object]) -> dict:
        file = tmp_path / "part.pdf"
        canvas = Canvas(str(file), pagesize=(842, 595))
        canvas.setFont("Helvetica", 12)
        draw(canvas)
        canvas.save()
        doc = read_document(file)
        jsonschema.Draft202012Validator(SCHEMA).validate(doc)
        return doc

    return run


def size(c: Canvas, x: float, y: float, text: str) -> None:
    c.drawString(x, y, text)
    c.line(x - 10, y - 4, x + 50, y - 4)


def values(doc: dict) -> list[str]:
    return sorted(c["text"] for c in doc["callouts"])


def test_title_block_border_and_tables_give_no_sizes(read):
    def draw(c):
        c.rect(30, 30, 782, 535)
        c.drawString(200, 575, "1")  # Zone
        size(c, 300, 300, "40")
        for x, wide, label, value in (
            (500, 100, "SCALE:", "1:2"),
            (600, 100, "MATERIAL:", "S235"),
            (700, 112, "REV", "3"),
        ):
            c.rect(x, 30, wide, 40)
            c.drawString(x + 4, 56, label)
            c.drawString(x + 40, 36, value)
        for row in range(4):  # A hole table
            for column in range(3):
                c.rect(600 + 50 * column, 400 + 20 * row, 50, 20)
                c.drawString(606 + 50 * column, 405 + 20 * row, f"{row + 1}{column}.5")

    doc = read(draw)
    assert values(doc) == ["40"]
    assert doc["title_block"] == {"scale": "1:2", "material": "S235", "revision": "3"}
    assert [n["reason"] for n in doc["not_read"]] == ["Tables are not read yet"]  # T1.36


def test_extension_lines_around_a_number_are_not_a_box(read):
    def draw(c):
        c.drawString(100, 300, "40")
        for y in (296, 312):
            c.line(60, y, 180, y)
        for x in (98, 116):
            c.line(x, 250, x, 360)
        size(c, 300, 300, "41")
        c.rect(298, 296, 18, 17)

    assert {c["size"]: c.get("mark") for c in read(draw)["callouts"]} == {"40": None, "41": "boxed"}


def test_a_box_with_one_side_that_runs_on_is_flagged(read):
    def draw(c):
        c.drawString(100, 300, "40")
        c.rect(98, 296, 18, 17)
        c.line(40, 296, 180, 296)

    (callout,) = read(draw)["callouts"]
    assert callout["mark"] == "boxed"
    assert "not certain" in callout["flags"][0]


def test_item_numbers_are_named_and_not_hidden(read):
    def draw(c):
        size(c, 300, 300, "40")
        c.circle(103.5, 304, 10)
        c.drawString(100, 300, "7")

    doc = read(draw)
    assert values(doc) == ["40"]
    assert any("item number: 7" in r for r in doc["remarks"])


def test_a_series_of_names_is_no_size_when_sizes_have_a_comma(read):
    def draw(c):
        for i, text in enumerate(("10,5", "20,5", "30,5", "40,5", "50,5", "60,5", "70,5")):
            size(c, 100 + 90 * i, 100, text)
        for i in range(3):
            c.drawString(100 + 90 * i, 300, f"1.{i + 1}")

    doc = read(draw)
    assert len(doc["callouts"]) == 7
    assert any("1.1, 1.2, 1.3" in r for r in doc["remarks"])


def test_the_same_series_with_a_point_everywhere_is_flagged(read):
    def draw(c):
        for i in range(3):
            size(c, 100 + 90 * i, 300, f"1.{i + 1}")

    assert all("name" in c["flags"][0] for c in read(draw)["callouts"])


def test_a_number_without_a_dimension_line_is_flagged(read):
    (callout,) = read(lambda c: c.drawString(100, 300, "40"))["callouts"]
    assert callout["flags"] == ["No dimension line was found beside it"]


def test_a_number_in_a_surface_finish_sign_is_no_length(read):
    def draw(c):
        c.drawString(100, 300, "1.6")
        c.line(108, 282, 101, 294)
        c.line(108, 282, 120, 303)
        c.line(101, 294, 115, 294)

    (callout,) = read(draw)["callouts"]
    assert callout["kind"] == "surface_finish"
    assert callout["flags"]


def test_a_note_with_a_size_inside_is_shown(read):
    doc = read(lambda c: c.drawString(100, 300, "BREAK ALL EDGES 0.5x45°"))
    assert doc["notes"] == ["BREAK ALL EDGES 0.5x45°"]
    assert "size" in doc["not_read"][0]["reason"]


@pytest.mark.parametrize("text", ["1/4-20 UNC", "45°30'", "M4x0.7 ? 8"])
def test_what_does_not_fit_goes_to_not_read(read, text):
    doc = read(lambda c: size(c, 100, 300, text))
    assert not doc["callouts"]
    assert len(doc["not_read"]) == 1


def test_every_text_ends_somewhere(read, tmp_path):
    texts = ["40", "Ø8 H7", "1/4-20 UNC", "SECTION A-A", "PAINT BLACK", "0", "A", "R5", "Ø5 ⌵"]

    def draw(c):
        for i, text in enumerate(texts):
            c.drawString(100, 100 + 40 * i, text.replace("⌵", "%%"))

    read(draw)
    (page,) = read_pages(tmp_path / "part.pdf")
    ends = len(page.callouts) + len(page.notes) + len(page.left_out) + len(page.not_read)
    assert ends == len(page.groups) == len(texts)


def test_the_unit_is_never_assumed_silently(read):
    assert read(lambda c: size(c, 100, 300, "40"))["remarks"] == [
        "No unit is printed. All values are taken as mm. Check the unit",
        "Not read from the title block: title, number, revision, material, projection. Look on the sheet",
    ]
    assert read(lambda c: c.drawString(100, 300, "ALL DIMENSIONS IN INCHES"))["unit"] == "inch"


def test_a_page_that_cannot_be_read_is_not_read_as_a_whole(read):
    doc = read(lambda c: c.line(10, 10, 500, 500))
    assert doc["not_read"][0]["box"] == [0, 0, 842, 595]


def test_two_limits_over_each_other(read):
    def draw(c):
        c.drawString(100, 313, "25.02")
        c.drawString(100, 300, "24.98")
        c.line(80, 296, 150, 296)
        c.drawString(300, 313, "31.0")  # Two sizes, each on its own line
        c.line(290, 311, 340, 311)
        c.drawString(300, 300, "30.8")
        c.line(290, 296, 340, 296)

    callouts = {c["text"]: c for c in read(draw)["callouts"]}
    assert callouts["25.02/24.98"]["limits"] == {"upper": "25.02", "lower": "24.98"}
    assert "size" not in callouts["25.02/24.98"]
    assert {"31.0", "30.8"} < set(callouts)


def test_a_shaded_view_does_not_take_long(tmp_path):
    canvas = Canvas(str(tmp_path / "part.pdf"), pagesize=(842, 595))
    canvas.drawString(100, 300, "25.0")
    for i in range(1500):
        path = canvas.beginPath()
        path.moveTo(200 + i % 300, 200)
        for k in range(100):
            path.lineTo(200 + (i + 7 * k) % 300, 200 + (i * k) % 200)
        canvas.drawPath(path)
        canvas.line(100 + i % 40, 320 + i % 37, 103 + i % 40, 322 + i % 37)
    canvas.save()
    (page,) = read_pages(tmp_path / "part.pdf", Limits(seconds_per_page=15))
    assert page.callouts[0]["size"] == "25.0"


@pytest.mark.parametrize(
    ("note", "found"),
    [("GENERAL TOLERANCES ISO 2768-1:1989-m", "ISO 2768-1:1989-m"), ("TOL. ISO 2768 - mK", "ISO 2768 - mK"),
     ("UNLESS OTHERWISE SPECIFIED ±0.1", "UNLESS OTHERWISE SPECIFIED ±0.1"), (".XX ±0.05", ".XX ±0.05"),
     ("ISO 2768:2026-m", "ISO 2768:2026-m"), ("PAINT 100 ±20 THICK", None)],
)  # fmt: skip
def test_general_tolerance_is_kept_as_printed(read, note, found):
    assert read(lambda c: c.drawString(100, 300, note))["title_block"].get("general_tolerance") == found


def reasons(doc: dict) -> list[str]:
    return [n["reason"] for n in doc["not_read"]]


def outlined(c: Canvas, x: float, y: float, count: int) -> None:
    """Digits as filled shapes: a 5 has 12 corners."""
    five = ((0, 0), (5, 0), (5, 5), (1, 5), (1, 7), (5, 7), (5, 8), (0, 8), (0, 4), (4, 4), (4, 1), (0, 1))
    for i in range(count):
        path = c.beginPath()
        path.moveTo(x + 7 * i, y)
        for a, b in five[1:]:
            path.lineTo(x + 7 * i + a, y + b)
        path.close()
        c.drawPath(path, stroke=0, fill=1)


def test_text_drawn_as_shapes_is_reported(read):
    def draw(c):
        size(c, 300, 300, "40")
        outlined(c, 100, 200, 4)  # A frame: three cells with their own gaps
        outlined(c, 140, 200, 1)
        outlined(c, 160, 200, 1)

    doc = read(draw)
    assert values(doc) == ["40"]
    assert reasons(doc) == ["Text here is drawn as shapes, so it could not be read"]
    left, top, right, bottom = doc["not_read"][0]["box"]
    assert (left, top, right, bottom) == pytest.approx((100, 387, 165, 395), abs=0.5)
    assert any("drawn as shapes" in r for r in doc["remarks"])


def test_arrows_symbols_and_searchable_shapes_are_not_reported(read):
    def draw(c):
        size(c, 300, 300, "40")
        for x in (100, 108, 116, 124):  # Arrows
            path = c.beginPath()
            path.moveTo(x, 200)
            path.lineTo(x + 6, 202)
            path.lineTo(x + 6, 198)
            path.close()
            c.drawPath(path, stroke=0, fill=1)
        outlined(c, 500, 200, 1)  # One symbol
        outlined(c, 600, 200, 4)  # The same place also holds real text
        c.drawString(600, 200, "5555")

    assert not any("drawn as shapes" in r for r in reasons(read(draw)))


def test_half_a_callout_is_flagged(read):
    def draw(c):
        size(c, 300, 300, "40")
        c.drawString(100, 400, "Ø5 THRU")
        c.drawString(100, 386, "82° by hand 3")

    flags = {c["text"]: c.get("flags", []) for c in read(draw)["callouts"]}
    assert flags == {"40": [], "Ø5 THRU": ["It may go on in the text beside it: 82° by hand 3"]}


def test_a_tolerance_behind_thru_belongs_to_the_hole(read):
    def draw(c):
        c.drawString(100, 400, "2X Ø9.0 THRU")
        c.setFont("Helvetica", 7)
        c.drawString(182, 406, "+0.2")
        c.drawString(182, 398, "0")

    (hole,) = read(draw)["callouts"]
    assert (hole["size"], hole["upper"], hole["lower"], hole["through"]) == ("9.0", "+0.2", "0", True)


def test_a_note_that_starts_with_a_size_is_shown(read):
    doc = read(lambda c: c.drawString(100, 400, "12.5 wide slot"))
    assert doc["notes"] == ["12.5 wide slot"]
    assert reasons(doc) == ["This note holds a size that was not read as a value"]


def test_zone_numbers_stay_out_when_text_stands_below_the_frame(read):
    def draw(c):
        c.rect(20, 20, 802, 555)
        c.rect(34, 34, 774, 527)
        for x, zone in ((100, "3"), (300, "2"), (500, "1")):
            c.drawString(x, 23, zone)
            c.line(x - 10, 21, x + 30, 21)
        c.drawString(60, 6, "Educational Product. For Instructional Use Only.")
        size(c, 300, 300, "40")

    assert values(read(draw)) == ["40"]


def test_stars_mean_what_the_sheet_says(read):
    def draw(c):
        for y, text in ((500, "40*"), (450, "41**"), (400, "42***"), (350, "43")):
            size(c, 100, y, text)
        c.drawString(500, 200, "* Reference dimensions.")
        c.drawString(500, 180, "** Dimensions provided by the tool.")

    found = {c["text"]: (c["size"], c.get("mark"), c.get("flags")) for c in read(draw)["callouts"]}
    assert found == {
        "40*": ("40", "bracketed", None),
        "41**": ("41", None, ["Marked **: Dimensions provided by the tool."]),
        "42***": ("42", None, ["Marked ***, and no note explains it"]),
        "43": ("43", None, None),
    }


def test_inch_sizes_without_a_zero_in_front(read):
    def draw(c):
        size(c, 100, 400, ".438")
        size(c, 100, 300, ".313")
        c.setFont("Helvetica", 9)
        c.drawString(126, 307, "+.001")
        c.drawString(126, 297, "-.000")

    found = {c["size"]: (c.get("upper"), c.get("lower")) for c in read(draw)["callouts"]}
    assert found == {".438": (None, None), ".313": ("+.001", "-.000")}


def test_a_size_in_the_gap_of_an_upright_line_has_a_dimension_line(read):
    def draw(c):
        c.drawString(100, 400, "63.00")
        c.line(116, 440, 116, 412)
        c.line(116, 360, 116, 397)
        c.drawString(300, 400, "1.00")  # The number stands under its line
        c.line(311, 440, 311, 412)
        c.drawString(500, 400, "7")  # Could be the name of a hole
        c.line(503, 440, 503, 412)
        c.drawString(600, 400, "8.5")  # The line passes beside the middle
        c.line(620, 440, 620, 412)

    flagged = {c["text"] for c in read(draw)["callouts"] if "flags" in c}
    assert flagged == {"7", "8.5"}


@pytest.mark.parametrize("mark", ["", ".", ")"])
def test_numbers_of_notes_are_no_sizes(read, mark):
    def draw(c):
        size(c, 300, 300, "40")
        for i, text in enumerate(("Deburr all edges", "Paint it black", "Keep it dry"), 1):
            c.drawString(100, 500 - 14 * i, f"{i}{mark}")
            c.drawString(120, 500 - 14 * i, text)

    doc = read(draw)
    assert values(doc) == ["40"]
    assert doc["not_read"] == []


def test_one_number_beside_words_stays_a_value(read):
    def draw(c):
        c.drawString(100, 300, "12")
        c.drawString(120, 300, "wide slot")

    assert values(read(draw)) == ["12"]


def test_a_tolerance_table_is_joined_row_by_row(read):
    def draw(c):
        size(c, 300, 300, ".438")
        c.setFont("Helvetica", 8)
        rows = (("MATERIAL", "S235"), ("SCALE", "1:2"), (".X", "± 0.03"), ("X.XX", "± 0.010"), ("X.XXX", "± 0.005"))
        for i, (name, text) in enumerate(rows):
            for x, wide, words in ((600, 60, name), (660, 60, text)):
                c.rect(x, 100 - 8 * i, wide, 8)
                c.drawString(x + 4, 102 - 8 * i, words)

    assert read(draw)["title_block"]["general_tolerance"] == ".X ± 0.03; X.XX ± 0.010; X.XXX ± 0.005"


@pytest.mark.parametrize("name", ["EX-01", "EX-02", "EX-03", "EX-04", "EX-05"])
def test_a_callout_that_gets_lost_shows_up_as_not_read(name):  # S1.12
    """Takes away each value of a practice drawing in turn, as a mistake in the reader would."""
    (file,) = (ROOT / "benchmarks" / "practice").glob(f"{name}_*.pdf")
    page = pdfium.PdfDocument(file)[0]
    view = PageView(page)
    characters, strokes = read_characters(page, view), read_strokes(page, view)
    count = len(read_page(characters, strokes, view.width, view.height).callouts)
    assert count >= 5
    for i in range(count):
        reading = read_page(characters, strokes, view.width, view.height)
        assert LOST not in [p["reason"] for p in reading.not_read]
        left, top, right, bottom = reading.callouts.pop(i)["box"]
        report_lost(characters, reading)
        found = [p["box"] for p in reading.not_read if p["reason"] == LOST]
        assert any(b[0] < right and b[2] > left and b[1] < bottom and b[3] > top for b in found), i


def test_sizes_outside_a_long_line_are_not_taken_for_the_border(read):
    def draw(c):
        c.line(20, 60, 820, 60)  # A line of the part, close to the edge of the sheet
        size(c, 300, 300, "40")
        size(c, 100, 40, "M6")
        size(c, 300, 40, "14.75 ±0.05")
        size(c, 500, 40, "8")

    assert values(read(draw)) == ["14.75 ±0.05", "40", "8", "M6"]


def test_numbers_outside_the_frame_are_zones_only_when_they_count_up(read):
    def draw(numbers):
        def run(c):
            c.rect(30, 30, 782, 535)
            size(c, 300, 300, "40")
            for i, n in enumerate(numbers):
                c.drawString(100 + 200 * i, 15, n)

        return run

    assert values(read(draw(("3", "2", "1")))) == ["40"]
    doc = read(draw(("8", "3", "2")))
    assert values(doc) == ["40"]
    assert reasons(doc) == ["This number stands outside the drawing frame"] * 3


def test_a_size_in_the_corner_of_the_title_block_is_shown(read):
    def draw(c):
        size(c, 300, 300, "40")
        for x, y, name in (
            (500, 30, "SCALE: 1:2"),
            (600, 30, "MATERIAL: S235"),
            (700, 30, "REV 3"),
            (700, 70, "DATE: 1.1."),
        ):
            c.rect(x, y, 100, 40)
            c.drawString(x + 4, y + 26, name)
        c.drawString(540, 90, "Ø12")

    doc = read(draw)
    shown = [c["text"] for c in doc["callouts"]] + reasons(doc)
    assert "Ø12" in shown or "This size stands inside the title block or a table" in shown


def test_a_countersink_on_the_next_lines_with_a_drawn_sign(read):
    def draw(c):
        c.drawString(100, 400, "Ø5.5 THRU")
        c.lines([(100, 395, 104.5, 390.5), (104.5, 390.5, 109, 395)])  # The V of a countersink, on the second line
        c.drawString(112, 386, "Ø11 X 90°")

    (hole,) = read(draw)["callouts"]
    assert hole["countersink"] == {"diameter": "11", "angle": "90"}


def test_bend_notes_are_named(read):
    doc = read(lambda c: (c.drawString(100, 400, "UP 90° R 1.2"), size(c, 300, 300, "40")))
    assert values(doc) == ["40"]
    assert doc["notes"] == ["UP 90° R 1.2"]
    assert reasons(doc) == ["Bend notes are not read as values yet"]


@pytest.mark.parametrize("behind", ["", "in stock"])
def test_a_fraction_is_shown_and_its_digits_are_no_sizes(read, behind):
    def draw(c):
        c.drawString(311, 300, behind)
        c.drawString(292, 300, "2")
        c.drawString(300, 306, "3")
        c.drawString(300, 294, "4")
        c.line(299, 303.5, 308, 303.5)

    doc = read(draw)
    assert values(doc) == []
    assert len(doc["not_read"]) == 1


def test_a_zero_line_is_shown(read):
    doc = read(lambda c: size(c, 300, 300, "0"))
    assert values(doc) == []
    assert "no row of sizes" in doc["not_read"][0]["reason"]


def test_the_zero_of_a_row_of_sizes_is_a_size(read):
    doc = read(lambda c: [size(c, 300, y, text) for y, text in ((300, "0"), (330, "7.5"), (380, "20.0"))])
    assert values(doc) == ["0", "20.0", "7.5"]


def block(c: Canvas, cells: list[tuple[int, int, int, int, str]]) -> None:
    """A title block at the bottom right: left, bottom, width, height and text of each field."""
    c.rect(30, 30, 782, 535)
    for x, y, wide, high, text in cells:
        c.rect(x, y, wide, high)
        c.drawString(x + 4, y + high - 14, text)


def test_values_beside_labels_and_never_another_label(read):
    def draw(c):
        block(
            c,
            [
                (500, 90, 90, 20, "SCALE"), (590, 90, 222, 20, ": 1 : 2 MM"),
                (500, 70, 90, 20, "MATERIAL"), (590, 70, 222, 20, "S235"),
                (500, 50, 90, 20, "WEIGHT"), (590, 50, 222, 20, "SHEET 1 OF 1"),
                (500, 30, 90, 20, "DATE"), (590, 30, 222, 20, "WEIGHT RANGE : -"),
            ],
        )  # fmt: skip

    block_read = read(draw)["title_block"]
    assert block_read["scale"].replace(" ", "") == "1:2"
    assert block_read["material"] == "S235"
    assert not {"weight", "date"} & block_read.keys()


def test_values_below_labels_in_other_languages(read):
    def draw(c):
        block(
            c,
            [
                (500, 70, 100, 20, "ESCALA"), (600, 70, 100, 20, "TÍTULO"), (700, 70, 112, 20, "PESO"),
                (500, 50, 100, 20, "1:5"), (600, 50, 100, 20, "Soporte"), (700, 50, 112, 20, "2.4 kg"),
            ],
        )  # fmt: skip

    assert read(draw)["title_block"] == {"scale": "1:5", "title": "Soporte", "weight": "2.4 kg"}


def flags(doc: dict, text: str) -> str:
    (found,) = [c for c in doc["callouts"] if c["text"] == text]
    return " ".join(found.get("flags", []))


@pytest.mark.parametrize("says, unit, doubt", [("INCHES", "mm", True), ("MILLIMETERS", "mm", False), ("", "mm", False)])
def test_the_number_in_front_of_the_brackets_decides_the_unit(read, says, unit, doubt):
    def draw(c):
        size(c, 300, 300, "20.04 [.789]")
        size(c, 300, 400, "38.1 [1.50]")
        size(c, 300, 200, "7")
        c.drawString(500, 60, f"DIMENSIONS ARE IN {says}" if says else "PLATE")

    doc = read(draw)
    assert doc["unit"] == unit
    assert [c["size"] for c in doc["callouts"]] == ["38.1", "20.04", "7"]
    assert all(("the sheet says inch" in flags(doc, c["text"])) == doubt for c in doc["callouts"])
    assert any("names mm and inch" in r for r in doc["remarks"]) == doubt


def test_inch_in_front_of_the_brackets(read):
    doc = read(lambda c: (size(c, 300, 300, "1.50 [38.1]"), size(c, 300, 400, ".250 [6.35]")))
    assert doc["unit"] == "inch"


def test_holes_with_numbers_that_a_table_explains(read):
    def draw(c):
        size(c, 100, 200, "3")
        size(c, 100, 300, "44")
        for row, texts in enumerate((("Hole", "Size", "X"), ("1", "6.6", "15"), ("2", "6.6", "87"), ("3", "10", "15"))):
            for column, text in enumerate(texts):
                c.rect(500 + 60 * column, 400 - 20 * row, 60, 20)
                c.drawString(505 + 60 * column, 405 - 20 * row, text)

    doc = read(draw)
    assert "a table on the sheet" in flags(doc, "3")
    assert not flags(doc, "44")


def test_a_small_table_with_one_row_and_the_boxed_number_that_points_to_it(read):
    def draw(c):
        for x, wide, text in ((500, 40, "1"), (540, 60, "M3"), (600, 80, "Hole")):
            c.rect(x, 400, wide, 20)
            c.drawString(x + 10, 405, text)
        c.rect(200, 200, 20, 20)
        c.drawString(207, 205, "1")

    doc = read(draw)
    assert values(doc) == ["1"]
    assert flags(doc, "1")
    assert "Tables are not read yet" in reasons(doc)


def test_zone_numbers_below_a_broken_frame(read):
    def draw(c):
        size(c, 300, 300, "40")
        c.line(30, 30, 200, 30)
        for i in range(4):
            c.drawString(100 + 180 * i, 12, str(4 - i))

    assert values(read(draw)) == ["40"]


def test_two_numbers_over_each_other_are_flagged(read):
    def draw(c):
        c.drawString(300, 311, "6.5")
        c.drawString(300, 300, "9.5")
        c.line(322, 307, 360, 307)

    doc = read(draw)
    assert "two limits" in flags(doc, "6.5")
    assert "two limits" in flags(doc, "9.5")


def test_a_number_at_the_end_of_a_name_is_flagged(read):
    def draw(c):
        c.drawString(300, 300, "201741-D0")
        c.drawString(367, 300, "9")

    assert "201741-D0" in flags(read(draw), "9")


@pytest.mark.parametrize(
    "note",
    [
        "6.350 [.2500] DWL.",
        "Modul X2 (ravnost 0,05 mm, ISO 1101)",
        "5/16 inch UNC threaded hole",
        "6.35 THRU TO SLOT",
    ],
)
def test_words_with_a_size_inside_are_listed(read, note):
    doc = read(lambda c: c.drawString(300, 300, note))
    assert doc["callouts"] or reasons(doc) == ["This note holds a size that was not read as a value"]


def test_a_part_full_of_small_lines_does_not_take_long(tmp_path):
    file = tmp_path / "dense.pdf"
    canvas = Canvas(str(file), pagesize=(842, 595))
    canvas.setFont("Helvetica", 12)
    size(canvas, 300, 300, "40")
    for i in range(20000):
        x, y = 280 + i % 200 * 0.4, 240 + i // 200 * 0.4
        canvas.line(x, y, x + 0.3, y + 0.3)
    canvas.save()
    start = time.perf_counter()
    read_pages(file)
    assert time.perf_counter() - start < 10


def capsule(c: Canvas, x: float, y: float, wide: float, high: float = 18) -> None:
    c.roundRect(x, y, wide, high, high / 2)


def test_sizes_in_inspection_frames_are_sizes(read):
    """A frame with round ends marks a size for inspection. It is no balloon, and no box."""

    def draw(c):
        for x, text, wide in ((100, "8", 28), (300, "11", 34), (500, "58,1", 46)):
            c.drawString(x, 300, text)
            capsule(c, x - (wide - c.stringWidth(text)) / 2, 295, wide)
            c.line(x - 40, 290, x + 60, 290)

    doc = read(draw)
    assert values(doc) == ["11", "58,1", "8"]
    assert not any("mark" in c or "flags" in c for c in doc["callouts"])


def test_only_whole_numbers_in_inspection_frames_are_in_doubt(read):
    def draw(c):
        c.drawString(100, 300, "8")
        capsule(c, 89, 295, 28)
        c.line(60, 290, 160, 290)

    (one,) = read(draw)["callouts"]
    assert "could be an item number" in one["flags"][0]


def test_a_round_balloon_beside_a_line_stays_an_item_number(read):
    def draw(c):
        size(c, 300, 200, "40")
        c.drawString(100, 300, "8")
        c.circle(103.3, 304, 11)
        c.line(60, 290, 160, 290)

    assert values(read(draw)) == ["40"]


def test_a_diameter_sign_in_front_of_a_frame(read):
    def draw(c):
        c.circle(80, 303, 4)
        c.line(77, 297, 83, 309)
        c.drawString(100, 300, "40")
        capsule(c, 90, 295, 34)
        c.line(60, 290, 160, 290)
        c.drawString(300, 300, "Ø")  # Nothing beside it
        size(c, 330, 340, "7")

    doc = read(draw)
    assert values(doc) in (["7", "Ø 40"], ["7", "Ø40"])
    assert "This diameter sign has no number beside it" in [n["reason"] for n in doc["not_read"]]


def test_holes_beside_a_number_are_no_signs(read):
    def draw(c):
        size(c, 100, 300, "23")
        c.circle(118, 308, 1.2)  # A hole where a degree sign would stand
        c.circle(400, 100, 1.2)  # The same hole at two other places
        c.circle(450, 100, 1.2)
        size(c, 300, 300, "58")
        c.circle(320, 306, 2)  # A hole with centre lines
        c.line(316, 306, 324, 306)
        c.line(320, 302, 320, 310)

    doc = read(draw)
    assert values(doc) == ["23", "58"]
    flags = {c["text"]: c.get("flags", []) for c in doc["callouts"]}
    assert "could be a degree sign" in flags["23"][0]
    assert not flags["58"]


def test_drawn_degree_signs_stay_when_no_ring_stands_alone(read):
    def draw(c):
        for x, text in ((100, "23"), (300, "45")):
            size(c, x, 300, text)
            c.circle(x + 16, 307, 1.2)

    assert values(read(draw)) == ["23°", "45°"]


@pytest.mark.parametrize("gap, found", [("   ", ["15,500", "8,500"]), ("  ", ["15,500", "8,500"])])
def test_two_sizes_in_one_text(read, gap, found):
    def draw(c):
        c.drawString(100, 300, f"8,500{gap}15,500")
        c.line(90, 296, 130, 296)
        c.line(134, 296, 190, 296)

    assert values(read(draw)) == found


@pytest.mark.parametrize("text, line", [("10  000", True), ("8,500  15,500", False)])
def test_two_numbers_without_proof_stay_unread(read, text, line):
    def draw(c):
        c.drawString(100, 300, text)
        if line:
            c.line(90, 296, 190, 296)

    doc = read(draw)
    assert values(doc) == []
    assert len(doc["not_read"]) == 1
