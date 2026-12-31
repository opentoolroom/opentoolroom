# SPDX-License-Identifier: Apache-2.0
"""Grouping, on small drawings that each show one trap."""

import math
from collections.abc import Callable
from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

from opentoolroom_core import PageGroup, read_pages
from opentoolroom_core.characters import Character
from opentoolroom_core.group import group_page

Draw = Callable[[Canvas], object]


@pytest.fixture
def read(tmp_path: Path) -> Callable[..., list[PageGroup]]:
    def run(draw: Draw, turn: int = 0, crop: bool = False) -> list[PageGroup]:
        file = tmp_path / "Ø part हिन्दी.pdf"
        canvas = Canvas(str(file), pagesize=(400, 300))
        canvas.setFont("Helvetica", 12)
        draw(canvas)
        if turn:
            canvas.setPageRotation(turn)
        if crop:
            canvas.setCropBox((20, 30, 400, 300))
        canvas.save()
        return read_pages(file)[0].groups

    return run


def texts(groups: list[PageGroup]) -> list[str]:
    return sorted(g.text for g in groups)


def close(groups: list[PageGroup]) -> list[str]:
    """Without spaces. How wide a gap must be for a space is not the point of a test."""
    return sorted(g.text.replace(" ", "") for g in groups)


def frame(c: Canvas, x: float, y: float, *widths: float, high: float = 18) -> None:
    for width in widths:
        c.rect(x, y, width, high)
        x += width


def diameter(c: Canvas, x: float, y: float) -> None:
    c.circle(x + 4.5, y + 4.2, 3.6)
    c.line(x + 2, y - 1, x + 7, y + 9.4)


def depth(c: Canvas, x: float, y: float) -> None:
    c.line(x, y + 8, x + 8, y + 8)
    c.line(x + 4, y + 8, x + 4, y)
    c.line(x + 1, y + 4.5, x + 4, y)
    c.line(x + 7, y + 4.5, x + 4, y)


def test_numbers_stay_as_printed(read):
    def draw(c):
        for i, text in enumerate(("25", "25.0", "25,0")):
            c.drawString(50, 50 + 40 * i, text)

    assert texts(read(draw)) == ["25", "25,0", "25.0"]


def test_two_sizes_side_by_side_stay_two(read):
    assert texts(read(lambda c: (c.drawString(50, 50, "18"), c.drawString(75, 50, "35")))) == ["18", "35"]


def test_stacked_tolerance_goes_upper_first(read):
    def draw(c):
        c.drawString(50, 50, "30")
        c.drawString(68, 43, "-0.2")
        c.drawString(68, 56, "+0.1")

    assert texts(read(draw)) == ["30 +0.1/-0.2"]


def test_small_tolerances_in_rows_go_to_their_own_size(read):
    def draw(c):
        for i in range(3):
            c.setFont("Helvetica", 12)
            c.drawString(50, 50 + 16 * i, f"{i + 1}0,5")
            c.setFont("Helvetica", 9)
            c.drawString(76, 53 + 16 * i, f"±0,{i + 1}")

    assert texts(read(draw)) == ["10,5 ±0,1", "20,5 ±0,2", "30,5 ±0,3"]


def test_chamfer_behind_a_tolerance(read):
    def draw(c):
        c.drawString(50, 50, "1.7")
        c.drawString(70, 50, "±0.3")
        c.drawString(97, 50, "x45°")

    assert close(read(draw)) == ["1.7±0.3x45°"]


@pytest.mark.parametrize("angle", [0, 45, 90, 137, 270])
def test_sloping_text_is_read_in_its_own_direction(read, angle):
    def draw(c):
        c.translate(200, 150)
        c.rotate(angle)
        c.drawString(0, 0, "2xR7.5")

    (group,) = read(draw)
    assert group.text == "2xR7.5"
    assert math.isclose(group.angle, -angle % 360, abs_tol=0.2)


@pytest.mark.parametrize("turn", [90, 180, 270])
def test_a_turned_page_gives_the_place_as_seen(read, turn):
    (group,) = read(lambda c: c.drawString(50, 60, "25.0"), turn=turn)
    left, top, right, bottom = group.box
    middle = (left + right) / 2, (top + bottom) / 2
    x, y = 62, 300 - 63.5  # Before the page is turned. ReportLab swaps the sides for 90 and 270
    seen = {90: (300 - y, x), 180: (400 - x, 300 - y), 270: (100 + y, 300 - x)}[turn]
    assert group.text == "25.0"
    assert group.angle == turn
    assert middle == pytest.approx(seen, abs=2)


def test_a_cut_margin_moves_the_place(read):
    (group,) = read(lambda c: c.drawString(50, 60, "25.0"), crop=True)
    assert group.box[0] == pytest.approx(30, abs=0.5)
    assert group.box[3] == pytest.approx(300 - 60 + 0.22 * 12, abs=0.5)


def test_boxed_size(read):
    def draw(c):
        c.drawString(52, 50, "40")
        c.rect(49, 46, 20, 17)
        c.drawString(150, 50, "41")

    assert {g.text: g.boxed for g in read(draw)} == {"40": True, "41": False}


def test_two_frames_share_one_datum_cell(read):
    def draw(c):
        for y, value in ((100, "0.2"), (118, "0.3")):
            frame(c, 50, y, 20, 30)
            c.drawString(75, y + 5, value)
            c.line(55, y + 5, 60, y + 14)  # Parallelism, drawn as two lines
            c.line(59, y + 5, 64, y + 14)
        c.rect(100, 100, 18, 36)
        c.drawString(105, 113, "A")

    assert texts(read(draw)) == ["∥ 0.2 A", "∥ 0.3 A"]


def test_a_centre_line_through_a_frame_does_not_split_it(read):
    def draw(c):
        frame(c, 50, 100, 20, 30, 18)
        c.line(55, 105, 60, 114)
        c.line(59, 105, 64, 114)
        c.drawString(75, 105, "0.2")
        c.drawString(105, 105, "B")
        c.line(74.5, 106, 74.5, 111)

    assert texts(read(draw)) == ["∥ 0.2 B"]


def test_hole_callout_on_two_lines(read):
    def draw(c):
        c.drawString(60, 114, "Ø3.3 THRU ALL")
        c.drawString(50, 100, "M4x0.7 - 6H THRU ALL")
        c.drawString(50, 60, "M5 THRU")
        c.drawString(50, 46, "M5 THRU")  # Two equal lines are two callouts

    assert texts(read(draw)) == ["M5 THRU", "M5 THRU", "Ø3.3 THRU ALL / M4x0.7 - 6H THRU ALL"]


def test_drawn_signs_are_recognised(read):
    def draw(c):
        diameter(c, 40, 50)
        c.drawString(50, 50, "8.5")
        c.drawString(50, 100, "M4x0.7")
        depth(c, 92, 100)
        c.drawString(102, 100, "8")
        c.drawString(50, 150, "30")
        c.line(66, 150, 72, 150)
        c.line(66, 154.5, 72, 154.5)
        c.line(69, 151.5, 69, 157.5)
        c.drawString(74, 150, "0.1")

    assert close(read(draw)) == ["30±0.1", "M4x0.7↧8", "Ø8.5"]


def test_a_depth_sign_never_joins_two_numbers_silently(read):
    def draw(c):
        c.drawString(50, 100, "M4x0.7")
        depth(c, 92, 100)
        c.line(93, 101, 99, 107)  # Now it is no sign that we know
        c.drawString(102, 100, "8")

    assert close(read(draw)) == ["M4x0.7\ufffd8"]


def test_a_circle_beside_a_number_is_not_a_diameter(read):
    def draw(c):
        c.circle(43, 54, 4)
        c.drawString(50, 50, "8.5")
        c.circle(143, 54, 4)
        c.line(137, 54, 149, 54)
        c.line(143, 48, 143, 60)
        c.drawString(152, 50, "9.5")

    assert not any("Ø" in t for t in texts(read(draw)))


def test_a_letter_of_the_symbol_font_is_not_taken_as_a_letter(read):
    def draw(c):
        c.drawString(50, 50, "20")
        c.setFont("Symbol", 12)
        c.drawString(64, 50, "\u03bc")

    assert "20m" not in texts(read(draw))


def test_position_drawn_in_a_wide_cell(read):
    def draw(c):
        frame(c, 50, 100, 24, 36, 20)
        c.circle(62, 109, 4.5)
        c.line(54, 109, 70, 109)
        c.line(62, 102, 62, 116)
        c.drawString(78, 105, "Ø0.2")
        c.drawString(115, 105, "A")

    assert texts(read(draw)) == ["⌖ Ø0.2 A"]


def test_an_unknown_drawn_sign_in_a_frame_is_shown_as_unread(read):
    def draw(c):
        frame(c, 50, 100, 20, 30)
        c.lines([(56, 104, 60, 114), (60, 114, 64, 104)])  # No sign of ISO 1101
        c.drawString(75, 105, "0.2")

    assert texts(read(draw)) == ["\ufffd 0.2"]


def fraction(c: Canvas, x: float, y: float, over: str, under: str, bar: float = 8) -> None:
    c.drawCentredString(x, y + 6, over)
    c.drawCentredString(x, y - 6, under)
    c.line(x - bar / 2, y + 3.5, x + bar / 2, y + 3.5)


@pytest.mark.parametrize("before, behind", [("", ""), ("2", ""), ("Ø", "THRU"), ("", "in stock")])
def test_a_stacked_fraction_stays_together(read, before, behind):
    def draw(c):
        c.drawRightString(97, 100, before)
        fraction(c, 103, 100, "3", "4")
        c.drawString(111, 100, behind)

    assert close(read(draw)) == [f"{before}3\u20444{behind}".replace(" ", "")]


def test_a_fraction_in_smaller_digits_than_the_text_behind_it(read):
    def draw(c):
        c.setFont("Helvetica", 9)
        c.drawString(100, 104.5, "1")
        c.drawString(98, 95.5, "16")
        c.line(97, 103, 109, 103)
        c.setFont("Helvetica", 13)
        c.drawString(113, 95.5, "in stock")

    assert close(read(draw)) == ["1\u204416instock"]


@pytest.mark.parametrize("over, under, bar", [("170", "175", 24), ("3", "4", 60), ("5", "10", 14), ("8", "4", 8)])
def test_two_sizes_with_a_line_between_are_no_fraction(read, over, under, bar):
    assert texts(read(lambda c: fraction(c, 100, 100, over, under, bar))) == sorted([over, under])


def test_a_drawn_sign_beside_text_that_is_larger_than_the_rest(read):
    def draw(c):
        c.setFont("Helvetica", 5)
        for i in range(12):
            c.drawString(20, 20 + 8 * i, "17.5")
        c.setFont("Helvetica", 12)
        diameter(c, 100, 100)
        c.drawString(112, 100, "25")

    assert "Ø25" in close(read(draw))


def bracket(c: Canvas, x: float, y: float, way: int) -> None:
    path = c.beginPath()
    path.moveTo(x, y - 2)
    path.curveTo(x + 2 * way, y + 2, x + 2 * way, y + 8, x, y + 12)
    c.drawPath(path)


def test_brackets_drawn_as_arcs_on_a_dimension_line(read):
    def draw(c):
        c.line(40, 104, 97, 104)
        c.line(131, 104, 190, 104)
        bracket(c, 99, 100, -1)
        c.drawString(102, 100, "49.0")
        bracket(c, 129, 100, 1)

    assert close(read(draw)) == ["(49.0)"]


def test_one_arc_beside_a_number_is_an_unread_sign(read):
    def draw(c):
        bracket(c, 99, 100, -1)
        c.drawString(102, 100, "49.0")

    assert close(read(draw)) == ["\ufffd49.0"]


def test_a_count_on_the_line_above_a_size(read):
    def draw(c):
        c.drawString(105, 114, "4X")
        c.drawString(100, 100, "14.00")

    assert close(read(draw)) == ["4X14.00"]


def test_a_count_in_the_middle_of_two_sizes_is_not_given_to_one(read):
    def draw(c):
        c.drawString(100, 114, "4X")
        c.drawString(100, 100, "14.00")
        c.drawString(100, 128, "15.00")

    assert close(read(draw)) == ["14.00", "15.00", "4X"]


def half_circles(c: Canvas, x: float, y: float, radius: float) -> None:
    c.arc(x - radius, y - radius, x + radius, y + radius, 0, 180)
    c.arc(x - radius, y - radius, x + radius, y + radius, 180, 180)


FRAME_SIGNS = {
    "⏊": lambda c: c.lines([(54, 104, 66, 104), (60, 104, 60, 114)]),
    "⏤": lambda c: c.line(54, 109, 66, 109),
    "⏥": lambda c: c.lines([(53, 105, 63, 105), (63, 105, 67, 112), (67, 112, 57, 112), (57, 112, 53, 105)]),
    "○": lambda c: half_circles(c, 60, 109, 4.5),
    "◎": lambda c: (half_circles(c, 60, 109, 5), half_circles(c, 60, 109, 2.5)),
    "⌭": lambda c: (c.circle(60, 109, 3), c.lines([(53, 104, 58, 114), (62, 104, 67, 114)])),
}


@pytest.mark.parametrize("sign", FRAME_SIGNS)
def test_the_signs_of_iso_1101_that_are_drawn_as_lines(read, sign):
    def draw(c):
        frame(c, 50, 100, 20, 30)
        FRAME_SIGNS[sign](c)
        c.drawString(75, 105, "0.2")

    assert texts(read(draw)) == [f"{sign} 0.2"]


def line(text: str, x: float, y: float) -> list[Character]:
    return [Character(c, x + 6 * i, y, 0, 12, 6) for i, c in enumerate(text)]


def test_a_larger_sign_from_a_symbol_font_does_not_part_two_lines():
    sink = Character("⌵", 88, 114, 0, 16, 12)
    (hole,) = group_page([*line("Ø2.4 THRU", 100, 100), sink, *line("Ø4 X 90°", 100, 114)], [])
    assert hole.text == "Ø2.4 THRU / ⌵Ø4 X 90°"


@pytest.mark.parametrize("turn", [0, 44.9, 23.5, 90])
def test_a_count_before_a_drawn_sign_in_slanted_text(read, turn):
    def draw(c):
        c.translate(150, 100)
        c.rotate(turn)
        c.drawString(0, 0, "4x")
        diameter(c, 17, 0)
        c.drawString(29, 0, "4,50")

    assert close(read(draw)) == ["4xØ4,50"]


def filled(c: Canvas, x: float, y: float, wide: float, high: float, parts: int = 4) -> None:
    """A bar in thin slices, as some programs fill their signs."""
    for i in range(parts):
        c.rect(x, y + high * i / parts, wide, high / parts, stroke=0, fill=1)


def test_a_plus_minus_that_is_filled_piece_by_piece(read):
    def draw(c):
        c.drawString(50, 100, "3")
        filled(c, 58.5, 103.6, 5, 0.9)
        filled(c, 60.6, 101.7, 0.9, 4.7)
        filled(c, 58.5, 99.9, 5, 0.9)
        c.drawString(64.5, 100, "0.015")

    assert close(read(draw)) == ["3±0.015"]


def test_a_filled_bar_alone_is_shown_as_unread(read):
    def draw(c):
        c.drawString(50, 100, "3")
        filled(c, 58.5, 103.6, 5, 0.9)
        c.drawString(64.5, 100, "0.015")

    assert all("3" != text and "0.015" != text for text in close(read(draw)))


def arrow(c: Canvas, x: float, y: float, long: float, wide: float) -> None:
    path = c.beginPath()
    path.moveTo(x, y)
    path.lineTo(x + long, y - wide / 2)
    path.lineTo(x + long, y + wide / 2)
    path.close()
    c.drawPath(path, stroke=0, fill=1)


@pytest.mark.parametrize("wide, found", [(4, ["11"]), (9, ["\ufffd11"])])  # The second could be a taper sign
def test_a_dimension_arrow_beside_a_number_is_no_sign(read, wide, found):
    def draw(c):
        arrow(c, 82, 104, 12, wide)
        c.line(82, 104, 98, 104)
        c.drawString(100, 100, "11")

    assert close(read(draw)) == found


def test_an_arrow_that_touches_another_sign_hides_nothing(read):
    def draw(c):
        arrow(c, 83, 104, 8, 3)
        c.circle(94.5, 104, 3.5)
        c.drawString(100, 100, "11")

    assert "11" not in close(read(draw))


def test_a_drawn_square_sign_only_in_front_of_a_number(read):
    def draw(c):
        c.rect(41, 100, 7, 7)
        c.drawString(50, 100, "30")
        c.drawString(150, 100, "40")
        c.rect(166, 100, 7, 7)

    assert close(read(draw)) == ["40\ufffd", "□30"]


@pytest.mark.parametrize("radius, found", [(1.5, ["0.2"]), (4, ["\ufffd0.2"])])
def test_only_a_small_circle_with_centre_lines_is_surely_a_hole(read, radius, found):
    """A larger one looks like the sign for position, and the frame around that sign could be hard to see."""

    def draw(c):
        c.circle(50, 104, radius)
        c.line(48 - radius, 104, 52 + radius, 104)
        c.line(50, 102 - radius, 50, 106 + radius)
        c.drawString(60, 100, "0.2")

    assert close(read(draw)) == found


def test_a_depth_with_a_tolerance_joins_its_hole():
    hole = line("2X Ø4.00 ±0.01", 100, 100)
    depth = line("↧ 6.00 ±0.02", hole[-1].x + 1.4 * hole[-1].size, 100)
    (whole,) = group_page([*hole, *depth], [])
    assert whole.text == "2X Ø4.00 ±0.01 ↧ 6.00 ±0.02"
