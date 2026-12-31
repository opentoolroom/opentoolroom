# SPDX-License-Identifier: Apache-2.0
"""T numbers are from the release plan. Limits were worked out by hand from the standards."""

from decimal import Decimal
from typing import Any

import pytest

from opentoolroom_packs.general import check_drawing
from opentoolroom_packs.general.fits import fit_limits
from opentoolroom_packs.general.general_tolerance import read_general_tolerance


def drawing(*callouts: dict[str, Any], tolerance: str = "", datums: str = "", unit: str = "mm") -> dict[str, Any]:
    title = {"general_tolerance": tolerance} if tolerance else {}
    return {"unit": unit, "title_block": title, "datums": list(datums), "callouts": list(callouts)}


def one(callout: dict[str, Any], **more: str) -> dict[str, Any]:
    return check_drawing(drawing(callout, **more))["callouts"][0]


def limits(callout: dict[str, Any], **more: str) -> tuple[str, str] | None:
    checks = one(callout, **more).get("checks")
    return (checks["low"], checks["high"]) if checks else None


# Deviations in micrometres, as printed in ISO 286-2 or worked out from ISO 286-1
FITS = {
    ("25", "H7"): (0, 21), ("25", "g6"): (-20, -7), ("30", "H7"): (0, 21), ("30.5", "H7"): (0, 25),
    ("10", "F7"): (13, 28), ("10", "h6"): (-9, 0), ("25", "js6"): (-6.5, 6.5), ("25", "JS7"): (-10.5, 10.5),
    ("25", "j6"): (-4, 9), ("25", "k6"): (2, 15), ("25", "k8"): (0, 33), ("25", "m6"): (8, 21),
    ("25", "n6"): (15, 28), ("25", "p6"): (22, 35), ("25", "s6"): (35, 48), ("50", "r6"): (34, 50),
    ("25", "J7"): (-9, 12), ("25", "K7"): (-15, 6), ("25", "M7"): (-21, 0), ("25", "N7"): (-28, -7),
    ("25", "N9"): (-52, 0), ("25", "P7"): (-35, -14), ("25", "P9"): (-74, -22), ("25", "S6"): (-44, -31),
    ("280", "M6"): (-41, -9), ("3", "H7"): (0, 10), ("500", "H7"): (0, 63), ("25", "D10"): (65, 149),
    # Worked examples of ISO 286-1:2010
    ("32", "H7"): (0, 25), ("100", "g6"): (-34, -12), ("90", "F7"): (36, 71), ("90", "f7"): (-71, -36),
    ("28", "P9"): (-74, -22), ("20", "K7"): (-15, 6), ("40", "U6"): (-71, -55), ("60", "M6"): (-24, -5),
}  # fmt: skip


@pytest.mark.parametrize(("size", "fit"), FITS)
def test_fit(size, fit):
    low, high = FITS[size, fit]
    assert fit_limits(Decimal(size), fit) == (Decimal(str(low)) / 1000, Decimal(str(high)) / 1000)


@pytest.mark.parametrize(
    ("size", "fit"),
    [("20", "t6"), ("25", "x6"), ("501", "H7"), ("25", "H14"), ("25", "K9"), ("1", "A9"), ("25", "Hg7")],
)
def test_a_fit_outside_the_tables_gives_no_number(size, fit):
    assert fit_limits(Decimal(size), fit) is None
    callout = one({"kind": "diameter", "size": size, "fit": fit}, tolerance="ISO 2768-m")
    assert "checks" not in callout
    assert "not in the tables" in callout["flags"][0]


def test_fit_limits_have_three_places():  # T1.2, T1.3
    assert limits({"kind": "diameter", "size": "25", "fit": "H7"}) == ("25.000", "25.021")
    assert limits({"kind": "diameter", "size": "25", "fit": "g6"}) == ("24.980", "24.993")
    assert limits({"kind": "diameter", "size": "25", "fit": "js6"}) == ("24.9935", "25.0065")


def test_printed_limits_are_compared_with_the_fit():
    right = {"kind": "diameter", "size": "25", "fit": "H7", "upper": "+0.021", "lower": "0"}
    assert "flags" not in one(right)
    assert "not those of H7" in one({**right, "upper": "+0.025"})["flags"][0]


def test_threads():  # T1.6
    assert "flags" not in one({"kind": "thread", "size": "8", "pitch": "1.25"})
    assert "flags" not in one({"kind": "thread", "size": "8", "pitch": "1,0"})
    assert "flags" not in one({"kind": "thread", "size": "3"})
    assert "no pitch" in one({"kind": "thread", "size": "8", "pitch": "1.5"})["flags"][0]
    assert "no thread size" in one({"kind": "thread", "size": "13"})["flags"][0]
    assert "not checked" in one({"kind": "thread", "size": "42", "pitch": "3"})["flags"][0]
    assert "must be printed" in one({"kind": "thread", "size": "15"})["flags"][0]


@pytest.mark.parametrize(
    ("size", "expected"),
    [("30", ("29.8", "30.2")), ("30.5", ("30.2", "30.8")), ("0.5", ("0.4", "0.6")), ("0.4", None),
     ("3", ("2.9", "3.1")),
     ("6", ("5.9", "6.1")), ("120", ("119.7", "120.3")), ("4000", ("3998", "4002")), ("4001", None)],
)  # fmt: skip
def test_general_tolerance(size, expected):  # T1.9
    callout = one({"kind": "length", "size": size}, tolerance="ISO 2768-mK")
    assert (("checks" in callout) and (callout["checks"]["low"], callout["checks"]["high"]) or None) == expected
    assert bool(callout.get("flags")) == (expected is None)
    assert "upper" not in callout and callout["size"] == size


@pytest.mark.parametrize("mark", ["boxed", "bracketed"])
def test_exact_and_reference_sizes_take_no_general_tolerance(mark):  # T1.8
    assert limits({"kind": "length", "size": "40", "mark": mark}, tolerance="ISO 2768-m") is None


def test_a_printed_tolerance_goes_before_the_general_one():
    callout = {"kind": "length", "size": "30", "upper": "+0,1", "lower": "-0,2"}
    assert one(callout, tolerance="ISO 2768-m")["checks"] == {"low": "29.8", "high": "30.1", "from": "Printed"}


def test_an_angle_gets_no_number():  # T1.10
    result = check_drawing(drawing({"kind": "angle", "size": "45"}, tolerance="ISO 2768-m"))
    assert "checks" not in result["callouts"][0]
    assert "shorter side" in result["remarks"][0]


@pytest.mark.parametrize(
    ("note", "calculated", "flagged"),
    [("ISO 2768-m", True, True), ("ISO 2768-1:1989-m", True, False), ("ISO 2768-m:1989", True, False),
     ("ISO 2768:2026-m", False, False)],
)  # fmt: skip
def test_editions_of_iso_2768(note, calculated, flagged):  # T1.37
    result = check_drawing(drawing({"kind": "radius", "size": "5"}, {"kind": "length", "size": "5"}, tolerance=note))
    radius, length = result["callouts"]
    assert ("checks" in radius, "checks" in length) == (calculated, calculated)
    assert ("flags" in radius) == flagged
    assert "flags" not in length
    if calculated:
        assert radius["checks"] == {"low": "4.5", "high": "5.5", "from": "ISO 2768-m, 1989"}
    else:
        assert "2026" in result["remarks"][0]


def test_own_tolerance_notes():
    note = "UNLESS OTHERWISE SPECIFIED .X ±0.2; .XX ±0.05; ANGLES ±1°"
    assert limits({"kind": "length", "size": "25.0"}, tolerance=note) == ("24.8", "25.2")
    assert limits({"kind": "length", "size": "25.00"}, tolerance=note, unit="inch") == ("24.95", "25.05")
    assert limits({"kind": "length", "size": "25"}, tolerance=note) is None
    assert limits({"kind": "length", "size": "25"}, tolerance="GENERAL TOLERANCE ±0,1") == ("24.9", "25.1")
    assert read_general_tolerance("ISO 2768-m; TOLERANCES ±0.1").problem
    assert read_general_tolerance("LINEAR ±0.1 HOLES ±0.05").problem
    assert read_general_tolerance("ISO 8015") is None
    only_angles = read_general_tolerance("ANGULAR+/- 0.5 DEG")
    assert (only_angles.angle, only_angles.single, only_angles.by_places) == (Decimal("0.5"), None, {})
    assert "checks" not in one({"kind": "length", "size": "25"}, tolerance="ANGULAR ±0.5°")
    assert limits({"kind": "angle", "size": "18"}, tolerance="ANGULAR ±0.5°") == ("17.5", "18.5")
    assert read_general_tolerance("ANGULAR: MACH ±0.5° BEND ±1°") is None
    assert read_general_tolerance("ANGULAR: MACH ±1 BEND ±2") is None
    assert str(read_general_tolerance("LINEAR ±0.15; ANGULAR ±0.5°").single) == "0.15"


def test_a_tolerance_table_with_a_rule_for_holes():
    holes = "Dimensional tolerances for all screw holes and counterbores shall be +/-0.20mm"
    note = f"{holes}; X. ± 0.5; X.° ± 1°; .X ± 0.2; .X° ± 0.5°; .XX ± 0.05; .XX° ± 0.1°"
    assert limits({"kind": "length", "size": "25"}, tolerance=note) == ("24.5", "25.5")
    assert limits({"kind": "length", "size": "25.00"}, tolerance=note) == ("24.95", "25.05")
    assert limits({"kind": "angle", "size": "45.0"}, tolerance=note) == ("44.5", "45.5")
    assert limits({"kind": "angle", "size": "45"}, tolerance=note) == ("44", "46")
    assert limits({"kind": "diameter", "size": "4.5"}, tolerance=note) == ("4.3", "4.7")
    hole = one({"kind": "diameter", "size": "4.50"}, tolerance=note)
    assert "checks" not in hole
    assert "Which one applies?" in hole["flags"][0]
    assert limits({"kind": "length", "size": "0"}, tolerance=note) is None  # The start of a row


def test_sizes_without_any_tolerance_are_named():
    result = check_drawing(drawing({"kind": "length", "size": "25"}))
    assert result["remarks"] == [
        "1 size has no tolerance, and no general tolerance was read. Look for one on the sheet"
    ]


def test_datums():  # T1.27, T1.29
    frame = {"kind": "gdt", "characteristic": "position", "size": "0.1", "datums": ["A", "C"]}
    assert one(frame, datums="AB")["flags"] == ["Datum C is not marked on the sheet"]
    assert "flags" not in one(frame, datums="AC")
    for name in ("flatness", "straightness", "circularity", "cylindricity"):
        assert "takes no datum" in one({**frame, "characteristic": name}, datums="AC")["flags"][0]
    assert "needs a datum" in one({**frame, "characteristic": "parallelism", "datums": []})["flags"][0]
    assert "flags" not in one({**frame, "characteristic": "parallelism", "datums": ["A-B"]}, datums="AB")


def test_a_tolerance_that_is_too_large_is_flagged():
    assert "very large" in one({"kind": "length", "size": "0.5", "upper": "+0.4", "lower": "-0.4"})["flags"][0]
    assert "flags" not in one({"kind": "length", "size": "0,6", "upper": "+0,3", "lower": "+0,1"})


def test_two_limits():
    assert limits({"kind": "length", "limits": {"upper": "25.02", "lower": "24.98"}}) == ("24.98", "25.02")


def test_the_printed_drawing_is_not_changed():
    before = drawing({"kind": "length", "size": "25"}, tolerance="ISO 2768-m")
    check_drawing(before)
    assert "checks" not in before["callouts"][0]


@pytest.mark.parametrize(
    ("word", "letter"), [("medium", "m"), ("Fine", "f"), ("COARSE", "c"), ("very coarse", "v"), ("m", "m")]
)
def test_classes_of_iso_2768_as_words(word, letter):
    for note in (f"ISO 2768 - {word}", f"ISO 2768-{word}", f"DIN ISO 2768 {word}"):
        assert read_general_tolerance(note).iso_class == letter


def test_a_table_by_number_of_decimals():
    note = ".X ± 0.03; X.XX ± 0.010; X.XXX ± 0.005; X.XXXX ± 0.0005; ANGULAR+/- 0.5 DEG"
    for size, low, high in ((".438", "0.433", "0.443"), ("1.50", "1.490", "1.510"), ("2.5", "2.47", "2.53")):
        assert limits({"kind": "length", "size": size}, tolerance=note, unit="inch") == (low, high)
    words = "TWO PLACE DECIMAL ±.01; THREE PLACE DECIMAL ±.005"
    assert limits({"kind": "length", "size": ".25"}, tolerance=words, unit="inch") == ("0.24", "0.26")
    plain = "TOLERANCES: X ±0.5 X.X ±0.2 X.XX ±0.1"
    assert limits({"kind": "length", "size": "70"}, tolerance=plain) == ("69.5", "70.5")
    assert limits({"kind": "length", "size": "7.0"}, tolerance=plain) == ("6.8", "7.2")
    assert read_general_tolerance(".XX ±0.1 .XX ±0.2").problem


def test_own_tolerance_is_not_used_when_the_unit_is_in_doubt():
    sheet = drawing({"kind": "length", "size": "25.00"}, tolerance=".XX ±.01")
    sheet["remarks"] = ["The sheet names mm and inch. All values are taken as mm. Check the unit"]
    result = check_drawing(sheet)
    assert "checks" not in result["callouts"][0]
    assert "not certain" in result["remarks"][1]


def test_a_general_tolerance_without_a_table_here_is_named():
    result = check_drawing(drawing({"kind": "length", "size": "20", "text": "20"}, tolerance="GB/T 1804-m"))
    assert "checks" not in result["callouts"][0]
    assert any("no table for the general tolerance on the sheet: GB/T 1804-m" in r for r in result["remarks"])


def test_a_size_with_one_printed_limit_does_not_take_the_general_tolerance():
    size = {"kind": "length", "size": "20", "text": "20 -0.013"}
    assert "checks" not in one(size, tolerance="ISO 2768-m")
    assert one(size | {"text": "20"}, tolerance="ISO 2768-m")["checks"]["from"].startswith("ISO 2768-m")
