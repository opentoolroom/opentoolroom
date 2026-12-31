# SPDX-License-Identifier: Apache-2.0
"""Title blocks and the division of a sheet, on small drawings that each show one trap."""

from collections.abc import Callable
from pathlib import Path

import pytest
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen.canvas import Canvas

from opentoolroom_core import read_document
from opentoolroom_core.labels import fitting, label_of

Cell = tuple[int, int, int, str]  # Left, bottom, width and the lines of text


@pytest.fixture
def read(tmp_path: Path) -> Callable[..., dict]:
    def run(draw: Callable[[Canvas], object]) -> dict:
        file = tmp_path / "part.pdf"
        canvas = Canvas(str(file), pagesize=(842, 595))
        canvas.setFont("Helvetica", 9)
        canvas.rect(30, 30, 782, 535)
        draw(canvas)
        canvas.save()
        return read_document(file)

    return run


def fields(c: Canvas, *cells: Cell, high: int = 30) -> None:
    for x, y, wide, text in cells:
        c.rect(x, y, wide, high)
        for i, line in enumerate(text.split("|")):
            c.drawString(x + 4, y + high - 11 - 13 * i, line)


@pytest.mark.parametrize(
    "text, found",
    [
        ("DWG NO.", ("number", "")),
        ("DWG NO.HL-01-R6", ("number", "HL-01-R6")),
        ("DERNIÈRE MISE À JOUR", ("date", "")),
        ("Масштаб", ("scale", "")),
        ("比例 SCALE", ("scale", "")),
        ("材料 / Material 6061-T6", ("material", "6061-T6")),
        ("图号", ("number", "")),
        ("材料：S235", ("material", "S235")),
        ("SIGNATURE", ("other", "")),
        ("KRESLIL /", ("other", "")),
        ("Input housing /", None),
        ("MATERIAL TO BE CAST ALUMINUM", None),
        ("BRACKET", None),
    ],
)
def test_labels(text, found):
    assert label_of(text) == found


@pytest.mark.parametrize(
    "name, text, value",
    [
        ("date", "Liam 9/30/2021", "9/30/2021"),
        ("date", "15th August 2020", "15th August 2020"),
        ("date", "WEIGHT RANGE 1.751", ""),
        ("date", "192.168.10.12", ""),
        ("scale", ": 1 : 2 MM", "1 : 2"),
        ("scale", "N.T.S.", "N.T.S."),
        ("scale", "?", ""),
        ("weight", "kg", ""),
        ("revision", "V2 BETA", "V2 BETA"),
        ("revision", "VRN-BP-VT-300 0", ""),
        ("number", "none", ""),
    ],
)
def test_a_value_must_look_like_its_field(name, text, value):
    assert fitting(name, text) == value


def test_a_text_over_the_line_between_two_fields_is_parted(read):
    def draw(c):
        fields(c, (500, 30, 40, "Rev."), (540, 30, 90, "Date of issue"), (630, 30, 182, "Title|Plate"))
        c.drawString(519, 34, "V1.2 07/01/22")

    block = read(draw)["title_block"]
    assert block == {"revision": "V1.2", "date": "07/01/22", "title": "Plate"}


def test_a_long_value_that_runs_into_the_next_field(read):
    def draw(c):
        fields(c, (500, 30, 60, "DES. N°"), (560, 30, 40, ""), (600, 30, 212, "ESCALA: 1:5"), (500, 60, 312, "TÍTULO:"))
        c.setFont("Helvetica", 14)
        c.drawString(506, 34, "Chapa_furadinha")

    block = read(draw)["title_block"]
    assert block["scale"] == "1:5"
    assert "title" not in block
    assert "material" not in block


def test_the_column_for_names_of_people_gives_no_title(read):
    def draw(c):
        fields(c, (300, 60, 60, ""), (360, 60, 80, "NAME"), (440, 60, 80, "SIGNATURE"), (520, 60, 80, "DATE"))
        fields(c, (300, 30, 60, "DRAWN"), (360, 30, 80, "ccchi"), (440, 30, 80, ""), (520, 30, 80, "12.12.2026"))
        fields(c, (600, 60, 212, "TITLE:"), (600, 30, 212, "SCALE: 1:5"))

    assert read(draw)["title_block"] == {"date": "12.12.2026", "scale": "1:5"}


def test_the_date_behind_the_name_of_the_maker(read):
    def draw(c):
        fields(c, (300, 30, 100, "DRAWN|Lewis"), (400, 30, 70, "2025-05-09"), (300, 60, 170, "CHECKED"))
        fields(c, (470, 30, 170, "DWG NO|A-12"), (640, 30, 172, "TITLE|Plate"))

    assert read(draw)["title_block"] == {"date": "2025-05-09", "number": "A-12", "title": "Plate"}


def test_labels_without_lines_around_them(read):
    def draw(c):
        c.drawString(500, 100, "Scale:")
        c.drawString(540, 100, "1:1")
        c.drawString(600, 100, "Fecha")
        c.drawString(700, 100, "Fecha")
        c.drawString(700, 88, "07/05/2026")

    assert read(draw)["title_block"] == {"scale": "1:1", "date": "07/05/2026"}


def test_the_scale_of_a_detail_is_not_the_scale_of_the_sheet(read):
    def draw(c):
        c.drawString(300, 300, "DETAIL A")
        c.drawString(300, 288, "SCALE")
        c.drawString(340, 288, "2:1")

    assert "scale" not in read(draw)["title_block"]


def test_a_parts_list_is_no_title_block(read):
    def draw(c):
        for row, (item, count, name, material) in enumerate(
            [("Item", "Qty", "Part Name", "Material"), ("1", "2", "Robot", "Steel"), ("2", "1", "Table", "Wood")]
        ):
            y = 500 - 20 * row
            fields(c, (400, y, 40, item), (440, y, 40, count), (480, y, 150, name), (630, y, 100, material), high=20)

    doc = read(draw)
    assert doc["title_block"] == {}
    assert "Tables are not read yet" in [n["reason"] for n in doc["not_read"]]


def test_the_newest_line_of_a_revision_table_is_not_the_revision(read):
    def draw(c):
        fields(c, (500, 535, 312, "REVISIONS"))
        fields(c, (500, 505, 40, "REV"), (540, 505, 180, "DESCRIPTION"), (720, 505, 92, "DATE"))
        fields(c, (500, 475, 40, "A"), (540, 475, 180, "RELEASE"), (720, 475, 92, "7/6/21"))

    assert read(draw)["title_block"] == {}


def test_letters_between_two_frames_do_not_join_the_views_to_a_table(read):
    def draw(c):
        c.rect(45, 45, 752, 505)
        for i, letter in enumerate("FEDCBA"):
            y = 45 + 84 * (5 - i)
            c.line(30, y, 45, y)
            c.drawString(34, y + 40, letter)
        c.drawString(300, 300, "161.53")
        c.line(290, 296, 350, 296)
        fields(c, (45, 45, 80, "NOME"), (125, 45, 80, "ASSINATURA"), (205, 45, 80, "DATA"), (285, 45, 90, "MATERIAL:"))

    doc = read(draw)
    assert [c["text"] for c in doc["callouts"]] == ["161.53"]
    assert doc["not_read"] == []


def test_chinese_and_english_labels(read):
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

    def draw(c):
        c.setFont("STSong-Light", 9)
        fields(c, (400, 60, 80, "零件号|PART NO."), (480, 60, 120, "SO101-004"), (600, 60, 100, "比例 SCALE|5:1"))
        fields(c, (400, 30, 80, "材料"), (480, 30, 120, "SPCC"), (600, 30, 100, "质量 g MASS|4.37"))
        c.drawString(100, 60, "未注线性与角度 GB/T1804-m级")

    block = read(draw)["title_block"]
    assert block == {
        "number": "SO101-004", "scale": "5:1", "material": "SPCC", "weight": "4.37 g",
        "general_tolerance": "GB/T1804-m",
    }  # fmt: skip


@pytest.mark.parametrize("note", ["ISO 2768 - m K", "DIN ISO 2768-f", "ISO 2768 (FINE)", "JIS B 0405-f"])
def test_general_tolerances_as_printed(read, note):
    assert read(lambda c: c.drawString(300, 100, note))["title_block"]["general_tolerance"] == note


@pytest.mark.parametrize(
    "name, printed, found",
    [
        ("date", "2026年4月16日", "2026年4月16日"),
        ("date", "25aug2013", "25aug2013"),
        ("date", "25abc2013", ""),
        ("number", "1 of 1", ""),
        ("number", "10 of 12 plates", "10 of 12 plates"),
    ],
)
def test_more_values(name, printed, found):
    assert fitting(name, printed) == found


def test_a_tolerance_in_its_own_field_and_names_of_other_fields(read):
    def draw(c):
        fields(c, (400, 30, 120, "Tolerance :|0.1mm"), (520, 30, 120, "Part|Sonar Mount"), (640, 30, 172, "Scale|1:2"))
        fields(c, (400, 60, 120, "Name"), (520, 60, 120, "Contact"), (640, 60, 172, "Material|S235"))

    assert read(draw)["title_block"] == {
        "general_tolerance": "0.1mm", "title": "Sonar Mount", "scale": "1:2", "material": "S235",
    }  # fmt: skip


def test_an_empty_title_block_cell_is_never_silent(read):
    """Seen on two sheets: the title had no label, or the finish has no place in the data format."""

    def draw(c):
        fields(c, (412, 30, 200, "TITLE|BASE PLATE"), (612, 30, 200, "DWG NO.|HL-01"), (412, 60, 200, "MATERIAL|S235"))
        fields(c, (612, 60, 200, "SURFACE TEXTURE|32"), (412, 90, 200, "FINISH"), (612, 90, 200, "SCALE|1:1"))

    doc = read(draw)
    assert doc["title_block"]["title"] == "BASE PLATE"
    assert "Not read from the title block: revision, projection. Look on the sheet" in doc["remarks"]
    # The empty FINISH field gives no warning
    assert [n["reason"] for n in doc["not_read"] if "finish" in n["reason"]] == [
        "The finish in the title block is not read as a value yet"
    ]
