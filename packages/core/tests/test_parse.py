# SPDX-License-Identifier: Apache-2.0
"""The grammar of callouts. T numbers are from the release plan."""

import pytest

from opentoolroom_core.parse import parse

RIGHT = {
    "Ø5 ⌵ Ø10 x 90°": {"kind": "diameter", "size": "5", "countersink": {"diameter": "10", "angle": "90"}},
    "4X Ø5.5 THRU / ⌵Ø11 X 90°": {
        "kind": "diameter", "size": "5.5", "count": 4, "through": True,
        "countersink": {"diameter": "11", "angle": "90"},
    },
    "Ø5 THRU CSK 90°": {"kind": "diameter", "size": "5", "through": True, "countersink": {"angle": "90"}},
    "Ø5 THRU ⌵100°": {"kind": "diameter", "size": "5", "through": True, "countersink": {"angle": "100"}},
    "Ø5 THRU ⌵Ø10.5": {"kind": "diameter", "size": "5", "through": True, "countersink": {"diameter": "10.5"}},
    "Ø5 THRU ⌵Ø10": {"kind": "diameter", "size": "5", "through": True, "countersink": {"diameter": "10"}},
    "Ø5 / Ø10 X 90° CSK": {"kind": "diameter", "size": "5", "countersink": {"diameter": "10", "angle": "90"}},
    "Ø.172 THRU / 82° countersink / For #8-32 x 2": {
        "kind": "diameter", "size": ".172", "count": 2, "through": True, "countersink": {"angle": "82"},
    },
    "M5x0.8 THRU / ⌵Ø6 X 90°": {
        "kind": "thread", "size": "5", "pitch": "0.8", "through": True,
        "countersink": {"diameter": "6", "angle": "90"},
    },
    "1 x 45": {
        "kind": "chamfer", "size": "1", "angle": "45",
        "flags": ["Read as a chamfer of 45°, but no degree sign is printed"],
    },
    "4X 45": {"kind": "length", "size": "45", "count": 4},
    ".438": {"kind": "length", "size": ".438"},
    "Ø.25": {"kind": "diameter", "size": ".25"},
    "2X .50": {"kind": "length", "size": ".50", "count": 2},
    ".313 +.001/-.000": {"kind": "length", "size": ".313", "upper": "+.001", "lower": "-.000"},
    "⌖ Ø.005 A": {
        "kind": "gdt", "characteristic": "position", "size": ".005", "diameter_zone": True, "datums": ["A"],
    },
    "R0.375 x 2": {"kind": "radius", "size": "0.375", "count": 2},
    "Ø0.112 THRU x 3": {"kind": "diameter", "size": "0.112", "through": True, "count": 3},
    "Ø0.260 ↧0.563 x 3": {"kind": "diameter", "size": "0.260", "depth": "0.563", "count": 3},
    "Ø28.6 (X2)": {"kind": "diameter", "size": "28.6", "count": 2},
    "TRUE R1.00": {"kind": "radius", "size": "1.00"},
    "2X Ø9.0 THRU +0.2/0": {
        "kind": "diameter", "size": "9.0", "count": 2, "through": True, "upper": "+0.2", "lower": "0",
    },
    "0.372 Major Dia.": {"kind": "diameter", "size": "0.372"},
    "12 DIA": {"kind": "diameter", "size": "12"},
    "25": {"kind": "length", "size": "25"},  # T1.1
    "25.0": {"kind": "length", "size": "25.0"},
    "25,0": {"kind": "length", "size": "25,0"},
    "9MM": {"kind": "length", "size": "9"},
    "Ø25 H7": {"kind": "diameter", "size": "25", "fit": "H7"},  # T1.2
    "Ø25g6": {"kind": "diameter", "size": "25", "fit": "g6"},
    "2xØ10 F7": {"kind": "diameter", "size": "10", "count": 2, "fit": "F7"},
    "4x M8x1.25 - 6H": {"kind": "thread", "count": 4, "size": "8", "pitch": "1.25", "fit": "6H"},  # T1.5
    "M8x1.5": {"kind": "thread", "size": "8", "pitch": "1.5"},  # T1.6
    "30 +0.1/-0.2": {"kind": "length", "size": "30", "upper": "+0.1", "lower": "-0.2"},  # T1.7
    "6.0 (+0.1/0.0)": {"kind": "length", "size": "6.0", "upper": "+0.1", "lower": "0.0"},
    "55 ±0.1": {"kind": "length", "size": "55", "upper": "+0.1", "lower": "-0.1"},
    "125° ±2°": {"kind": "angle", "size": "125", "upper": "+2", "lower": "-2"},
    "(120)": {"kind": "length", "size": "120", "mark": "bracketed"},  # T1.8
    "120 REF": {"kind": "length", "size": "120", "mark": "bracketed"},
    "120° TYP": {"kind": "angle", "size": "120", "typical": True},
    "1,7 ±0,3x45°": {"kind": "chamfer", "size": "1,7", "angle": "45", "upper": "+0,3", "lower": "-0,3"},
    "2x45°": {"kind": "chamfer", "size": "2", "angle": "45"},
    "4x 2x45°": {"kind": "chamfer", "size": "2", "angle": "45", "count": 4},
    "M4x0.7↧8": {"kind": "thread", "size": "4", "pitch": "0.7", "depth": "8"},  # T1.12
    "2XM3X0.5↧7MIN": {
        "kind": "thread", "count": 2, "size": "3", "pitch": "0.5", "depth": "7", "depth_minimum": True,
    },
    "Ø3.3 THRU ALL / M4x0.7 - 6H THRU ALL": {
        "kind": "thread", "size": "4", "pitch": "0.7", "fit": "6H", "drill": "3.3", "through": True,
    },
    "Ø5.0 THRU⌴6.25↧7.5": {
        "kind": "diameter", "size": "5.0", "through": True, "counterbore": {"diameter": "6.25", "depth": "7.5"},
    },
    "25.02/24.98": {"kind": "length", "limits": {"upper": "25.02", "lower": "24.98"}},  # T1.26
    "24.98-25.02": {"kind": "length", "limits": {"upper": "25.02", "lower": "24.98"}},  # T1.32
    "24.98 - 25.02": {"kind": "length", "limits": {"upper": "25.02", "lower": "24.98"}},
    "⌖ Ø0.2Ⓜ A BⓂ": {  # T1.28
        "kind": "gdt", "characteristic": "position", "size": "0.2", "diameter_zone": True, "datums": ["A", "B"],
        "modifiers": [{"sign": "Ⓜ", "on": "tolerance"}, {"sign": "Ⓜ", "on": "B"}],
    },
    "⏥ 0,1": {"kind": "gdt", "characteristic": "flatness", "size": "0,1", "datums": []},
    "Ø6.6 12 PL": {"kind": "diameter", "size": "6.6", "count": 12},  # T1.30
    "25.4 [1.00]": {"kind": "length", "size": "25.4"},  # T1.31
    "Ø8 SF Ø20": {"kind": "diameter", "size": "8", "counterbore": {"diameter": "20"}},  # T1.34
    "SR10": {"kind": "radius", "size": "10"},  # T1.35
    "SØ20": {"kind": "diameter", "size": "20"},
    "Ra 1,6": {"kind": "surface_finish", "size": "1,6"},
    "1.6 =": {"kind": "surface_finish", "size": "1.6", "lay": "="},
    "4x STANDOFF 3.5M3-3": {"kind": "hardware", "count": 4},
    "C1.0": {"kind": "chamfer", "size": "1.0", "angle": "45"},  # JIS and Chinese sheets
    "4-C1.0 ±0.02": {
        "kind": "chamfer", "size": "1.0", "angle": "45", "count": 4, "upper": "+0.02", "lower": "-0.02",
    },
    "2-Ø4.5 THRU": {"kind": "diameter", "size": "4.5", "count": 2, "through": True},
    "2-R3.0": {"kind": "radius", "size": "3.0", "count": 2},
    "4-M5THRU": {"kind": "thread", "size": "5", "count": 4, "through": True},
    "℄ 6.0 +0.03/+0.01": {"kind": "length", "size": "6.0", "upper": "+0.03", "lower": "+0.01"},
    "T=2.0mm": {"kind": "length", "size": "2.0"},
    "Ø4.4 DEEP1.2(BACK)": {"kind": "diameter", "size": "4.4", "depth": "1.2"},
    "2-Ø3.2 ↧ THRU / M4 -6H ↧ THRU": {
        "kind": "thread", "size": "4", "fit": "6H", "drill": "3.2", "count": 2, "through": True,
    },
    "2x M4 - 6H ↧8.0 / Ø3.3 ↧10.1": {
        "kind": "thread", "size": "4", "fit": "6H", "drill": "3.3", "depth": "8.0", "count": 2,
    },
}  # fmt: skip


@pytest.mark.parametrize("text", RIGHT)
def test_callout(text):
    assert parse(text) == RIGHT[text]


@pytest.mark.parametrize(
    "text",
    [
        "45°30'",  # T1.33
        "1/4-20 UNC",
        "18 35",
        "25 0.1/0.2",
        "M4x0.7\ufffd8",
        "\ufffd 0.2 A",
        "4x10",  # Four times 10, or 4 by 10?
        "0xØ5",
        "Ø10 THRU ↧5",
        "Ø8.5 ↧20 / M10x1.5",  # Whose depth is it?
        "25 MAX",
        "25 h",
        "R5°",
        "((5))",
        "",
        "A",
    ],
)
def test_what_does_not_fit_completely_is_not_read(text):
    assert parse(text) is None


def test_boxed_and_finish_come_from_the_lines_around_the_text():
    assert parse("40", boxed=True) == {"kind": "length", "size": "40", "mark": "boxed"}
    assert parse("1.6", finish=True) == {"kind": "surface_finish", "size": "1.6"}


def test_strange_limits_are_flagged():
    assert parse("30 -0.2/+0.1")["flags"]
    assert parse("Rz 6.3")["flags"]


@pytest.mark.parametrize("text", ["bearing (X2)", "BEARING", "2x BEARING", "Ø9 THRU +0.2/0 +0.1/0", "Ø9 ↧7 +0.2/0"])
def test_words_and_unclear_tolerances_are_not_read(text):
    assert parse(text) is None


def test_hardware_with_a_part_number_is_read():
    assert parse("4x STANDOFF 3.5M3-3") == {"kind": "hardware", "count": 4}
    assert parse("BEARING 6204") == {"kind": "hardware"}


@pytest.mark.parametrize(
    "text",
    [
        "Ø5 CSK 10",
        "Ø5 THRU ⌵Ø10 x 90",
        "Ø5 ⌵Ø10 x 90° ⌵Ø12 x 90°",
        "⌵Ø10 x 90°",
        "Ø5 FOR FUN",
        "Ø10 x 5",
        "4 x 10",
        "M8 x 20 x 3",
        "2x R5 x 2",
        "R5 x 2.5",
        "1.2.3",
        "5.",
        "TRUE 5",
    ],
)
def test_what_could_mean_two_things_is_not_read(text):
    assert parse(text) is None


ONE_LIMIT = "Only one limit is printed: {}. The other is probably 0, and no limits were calculated"


@pytest.mark.parametrize(
    "text, size, limit",
    [("20 -0.013", "20", "-0.013"), ("6-0.013", "6", "-0.013"), ("Ø12 +0,1", "12", "+0,1"), ("25 +0.1", "25", "+0.1")],
)
def test_a_size_with_one_limit_is_read_with_a_flag(text, size, limit):
    fields = parse(text)
    assert fields and fields["size"] == size and "upper" not in fields
    assert fields["flags"] == [ONE_LIMIT.format(limit)]


@pytest.mark.parametrize("text", ["12-34", "3 -2", "6 -4.5", "45° -0.5", "20 -0.013 x"])
def test_other_numbers_with_a_dash_are_not_read(text):
    assert parse(text) is None


def test_the_screw_or_thread_that_a_size_is_for():
    assert parse("6.8 for M8 thread") == {"kind": "length", "size": "6.8"}
    assert parse("R0.8 for M2 thread") == {"kind": "radius", "size": "0.8"}
    assert parse("6.8 for M8 thread and washer") is None


def test_a_square_is_flagged():
    fields = parse("□ 30")
    assert fields and fields["kind"] == "length" and fields["size"] == "30" and "square" in fields["flags"][0]


@pytest.mark.parametrize("text", ["2-20.00", "2-5.5", "C0.5.", "C1.0 X", "3.2 X 250.0"])
def test_a_dash_before_a_bare_number_stays_unread(text):
    assert parse(text) is None


@pytest.mark.parametrize(
    "text, size, says",
    [
        ("2x 4.5 X 9.0 THRU", "4.5", "not 9.0"),
        ("2-3.4 THRU", "3.4", "no diameter"),
        ("2-6.5 ↧3.4", "6.5", "no diameter"),
    ],
)
def test_slots_are_read_with_a_flag(text, size, says):
    found = parse(text)
    assert (found["kind"], found["size"], found["count"]) == ("length", size, 2)
    assert says in found["flags"][0]


def test_a_depth_with_its_own_tolerance():
    hole = parse("2XØ4.00 +0.012/0.000 ↧6.00±0.02")
    assert (hole["upper"], hole["lower"]) == ("+0.012", "0.000")
    assert (hole["depth"], hole["depth_upper"], hole["depth_lower"]) == ("6.00", "+0.02", "-0.02")
    assert "flags" not in hole
    assert parse("Ø4 H7 ↧6 +0.1/0")["depth_upper"] == "+0.1"
    assert parse("Ø4 ↧6±0.1") is None  # It could also be the tolerance of the hole
    assert "below the lower" in parse("Ø4 H7 ↧6 -0.2/-0.1")["flags"][0]
    assert "drill depth is not stored" in parse("Ø3.3 ↧10±0.1 / M4 ↧8")["flags"][0]
    assert parse("Ø4 H7 ↧6±") is None


def test_slots_with_a_depth():
    slot = parse("4 x 3.4 X 10.0 ↧2.0")
    assert (slot["count"], slot["size"], slot["depth"]) == (4, "3.4", "2.0")
    assert "without a depth" in parse("3.5 X 11.5 - ↧ DEEP")["flags"][1]


def test_an_abbreviation_of_thru():
    thread = parse("2-M4 THR")
    assert thread["through"] and thread["count"] == 2 and "THR is read" in thread["flags"][0]


def test_doubts_about_depths_and_counts():
    assert "without a depth" in parse("1 - Ø8.2 ↧")["flags"][0]
    assert "goes through" in parse("2 - Ø2.5 ↧ THRU / M3 -6H ↧2.0")["flags"][0]
    assert parse("Ø4.5THRU / REVERSE SIDE 2-⌴ Ø8.0 ↧4.5") == {
        "kind": "diameter",
        "size": "4.5",
        "count": 2,
        "through": True,
        "counterbore": {"diameter": "8.0", "depth": "4.5"},
    }
    assert parse("3- Ø4.5 THRU / 2-⌴ Ø8.0") is None


def test_the_tolerance_of_a_counterbore_is_named():
    found = parse("Ø3.0 THRU / ⌴ Ø5.0 +0.03/+0.01 ↧4.6")
    assert found["counterbore"] == {"diameter": "5.0", "depth": "4.6"}
    assert "+0.03/+0.01" in found["flags"][0]
