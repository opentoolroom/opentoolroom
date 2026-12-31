#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Draw the practice sheets EX-02 to EX-07, each with its right answer.

    uv run python benchmarks/make_practice.py [FOLDER]

They are test sheets, not real parts: each one holds cases that readers get wrong.
The answers are drafts until a person has compared them with the PDF files.
An answer that a person confirmed is never written over.
"""

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

from practice_sheet import HEIGHT, SIZE, WIDTH, Sheet, text_width

PRACTICE = Path(__file__).parent / "practice"


def sizes(folder: Path) -> Sheet:
    s = Sheet(folder, "EX-02", "Sizes and limits", "ISO 2768-m")
    s.frame()
    s.size(120, 520, "25", kind="length", size="25")
    s.size(270, 520, "25.0", kind="length", size="25.0")
    s.size(420, 520, "25,0", kind="length", size="25,0")
    s.size(570, 520, "30", kind="length", size="30")
    s.stacked(720, 520, "30", "+0.1", "-0.2", "30 +0.1/-0.2", kind="length", size="30", upper="+0.1", lower="-0.2")
    s.size(120, 440, "40", kind="length", size="40", mark="boxed")
    s.canvas.rect(120 - 9, 440 + 1.5, 18, 12)
    s.size(270, 440, "(120)", kind="length", size="120", mark="bracketed")
    s.stacked(420, 440, "", "25.02", "24.98", "25.02/24.98", kind="length", limits={"upper": "25.02", "lower": "24.98"})
    s.size(570, 440, "24.98-25.02", kind="length", limits={"upper": "25.02", "lower": "24.98"})
    s.size(720, 440, "24.98 - 25.02", kind="length", limits={"upper": "25.02", "lower": "24.98"})
    s.size(120, 360, "18", wide=24, kind="length", size="18")  # Two sizes in one row, with a small gap
    s.size(145, 360, "35", wide=24, kind="length", size="35")
    s.size(270, 360, "45°", kind="angle", size="45")
    s.hole(400, 350, "SR10", kind="radius", size="10")
    s.hole(550, 350, "SØ20", kind="diameter", size="20")
    s.note(90, "ALL DIMENSIONS IN MM")
    s.note(76, "GENERAL TOLERANCE ISO 2768-m")
    s.note(62, "=SUM(A1) IS TEXT AND NO FORMULA")
    s.note(48, "@ AT THE START OF A NOTE IS TEXT TOO")
    return s


def holes(folder: Path) -> Sheet:
    s = Sheet(folder, "EX-03", "Fits holes and threads", "ISO 2768-1:1989-m")
    s.frame()
    s.hole(60, 500, "Ø25 H7", kind="diameter", size="25", fit="H7")
    s.hole(210, 500, "Ø25 g6", kind="diameter", size="25", fit="g6")
    s.hole(360, 500, "Ø30 H7", kind="diameter", size="30", fit="H7")
    s.hole(510, 500, "Ø30.5 H7", kind="diameter", size="30.5", fit="H7")
    s.hole(660, 500, "Ø6.6 12 PL", kind="diameter", size="6.6", count=12)
    s.hole(60, 410, "4x M8x1.25 - 6H", kind="thread", count=4, size="8", pitch="1.25", fit="6H")
    s.hole(210, 410, "M8x1.5", kind="thread", size="8", pitch="1.5")
    s.hole(360, 410, "Ø9 THRU", "⌴Ø20", kind="diameter", size="9", through=True, counterbore={"diameter": "20"})
    s.hole(510, 410, "Ø9 THRU", "SF Ø20", kind="diameter", size="9", through=True, counterbore={"diameter": "20"})
    sink = {"diameter": "10", "angle": "90"}
    s.hole(660, 410, "Ø5 THRU", "⌵Ø10 x 90°", kind="diameter", size="5", through=True, countersink=sink)
    # The depth sign is lines here, not text
    s.hole(60, 320, "M4x0.7 ↧8", printed=("M4x0.7   8",), kind="thread", size="4", pitch="0.7", depth="8")
    x, y = 88 + text_width("M4x0.7") + 3.6, 348
    s.lines([(x - 2.4, y + 6.3), (x + 2.4, y + 6.3)], [(x, y + 6.3), (x, y)])
    s.lines([(x - 1.8, y + 2.2), (x, y), (x + 1.8, y + 2.2)])
    s.note(76, "ALL DIMENSIONS IN MM")
    s.note(62, "GENERAL TOLERANCE ISO 2768-1:1989-m")
    return s


def frames(folder: Path) -> Sheet:
    s = Sheet(folder, "EX-04", "Geometrical tolerances", "ISO 2768:2026-m")
    s.frame()
    s.canvas.rect(60, 420, 300, 80)
    s.datum(120, 388, "A")
    s.datum(260, 388, "B")
    place = {"characteristic": "position", "diameter_zone": True}
    s.cells(
        430, 500, "⌖", "Ø0.2 Ⓜ", "A", "B",
        size="0.2", datums=["A", "B"], modifiers=[{"sign": "Ⓜ", "on": "tolerance"}], **place,
    )  # fmt: skip
    s.cells(
        430, 460, "⌖", "Ø0.3", "A", "B Ⓜ",
        size="0.3", datums=["A", "B"], modifiers=[{"sign": "Ⓜ", "on": "B"}], **place,
    )  # fmt: skip
    s.cells(430, 420, "∥", "0.1", "C", characteristic="parallelism", size="0.1", datums=["C"])
    s.cells(620, 500, "⏥", "0.05", characteristic="flatness", size="0.05", datums=[])
    s.cells(620, 460, "⏥", "0.06", "A", characteristic="flatness", size="0.06", datums=["A"])
    s.cells(620, 420, "⏤", "0.02", "A", characteristic="straightness", size="0.02", datums=["A"])
    s.cells(620, 380, "○", "0.03", "A", characteristic="circularity", size="0.03", datums=["A"])
    s.cells(620, 340, "⌭", "0.04", "A", characteristic="cylindricity", size="0.04", datums=["A"])
    s.size(210, 530, "50", wide=300, kind="length", size="50")
    s.remarks.append("One frame names datum C, which is not on the sheet. Four frames of form tolerances name a datum")
    s.note(76, "ALL DIMENSIONS IN MM")
    s.note(62, "GENERAL TOLERANCE ISO 2768:2026-m")
    return s


def hard(folder: Path) -> Sheet:
    s = Sheet(folder, "EX-05", "Hard cases")
    s.frame()
    c = s.canvas
    s.size(120, 520, "25.4 [1.00]", kind="length", size="25.4")
    s.size(270, 520, "45°30'", kind="angle", size="45")
    s.remarks.append("45°30' has minutes, which the format cannot hold")
    # Signs that are lines: Ø, ± and a circle that is no sign
    s.hole(360, 500, "Ø12", printed=("   12",), kind="diameter", size="12")
    x, y = 388 + 3.6, 528 + 3.2
    c.circle(x, y, 2.9)
    c.line(x - 2.4, y - 3.9, x + 2.4, y + 3.9)
    s.size(570, 520, "60 ±0.2", printed="60    0.2", kind="length", size="60", upper="+0.2", lower="-0.2")
    x, y = 570 - text_width("60    0.2") / 2 + text_width("60 ") + 3, 524
    s.lines([(x - 2.4, y + 4), (x + 2.4, y + 4)], [(x, y + 6.4), (x, y + 1.6)], [(x - 2.4, y), (x + 2.4, y)])
    s.size(720, 520, "16", kind="length", size="16")
    c.circle(720 - text_width("16") / 2 - 6, 527, 2.9)
    # Text in other directions
    for x, y, turn, text in ((120, 400, 90, "70"), (270, 400, 45, "80")):
        c.saveState()
        c.translate(x, y)
        c.rotate(turn)
        c.line(-45, 0, 45, 0)
        for end, way in ((-45, 1), (45, -1)):
            c.line(end, -14, end, 6)
            c.line(end, 0, end + 6 * way, 2)
            c.line(end, 0, end + 6 * way, -2)
        s.write(-text_width(text) / 2, 4, text)
        c.restoreState()
        middle = (x - 7.2, y) if turn == 90 else (x - 5.1, y + 5.1)
        box = (middle[0] - 5, middle[1] - 5, middle[0] + 5, middle[1] + 5)
        s.answer(box, text, kind="length", size=text)
    rows = [("HOLE", "X", "Y", "SIZE"), ("A1", "10", "12", "Ø5"), ("A2", "30", "12", "Ø5"), ("B1", "20", "28", "Ø8")]
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            c.rect(420 + 50 * j, 420 - 18 * i, 50, 18)
            s.write(426 + 50 * j, 425 - 18 * i, cell)
    s.remarks.append("The hole table is not written as callouts")
    s.note(62, "ALL DIMENSIONS IN MM")
    return s


def turned(folder: Path) -> Sheet:
    """Pages that are stored turned and shown upright, and one with a cut margin."""
    s = Sheet(folder, "EX-06", "Turned pages")
    c = s.canvas
    for number, turn in enumerate((90, 180, 270, 0)):
        if number:
            s.next_page()
        c.setPageRotation(turn)
        c.setPageSize((WIDTH, HEIGHT))  # ReportLab itself swaps the sides for 90 and 270
        if turn:
            c.translate(*{90: (HEIGHT, 0), 180: (WIDTH, HEIGHT), 270: (0, WIDTH)}[turn])
            c.rotate(turn)
        else:  # The file is larger than what is shown
            c.setPageSize((WIDTH + 60, HEIGHT + 40))
            c.setCropBox((30, 20, 30 + WIDTH, 20 + HEIGHT))
            c.translate(30, 20)
        s.frame()
        first = 11 + number
        s.size(200, 500, f"{first}.5", kind="length", size=f"{first}.5")
        s.hole(400, 400, f"Ø{first} H7", kind="diameter", size=str(first), fit="H7")
        s.write(40, 62, "ALL DIMENSIONS IN MM")
    s.notes.append("ALL DIMENSIONS IN MM")
    return s


# Digits as strokes on a field of 4 by 6, as in a CAD program that saves letters as lines
STROKES = {
    "0": [[(0, 0), (4, 0), (4, 6), (0, 6), (0, 0)]],
    "2": [[(0, 6), (4, 6), (4, 3), (0, 3), (0, 0), (4, 0)]],
    "4": [[(3, 0), (3, 6), (0, 2), (4, 2)]],
    "5": [[(4, 6), (0, 6), (0, 3), (4, 3), (4, 0), (0, 0)]],
    "8": [[(0, 0), (4, 0), (4, 6), (0, 6), (0, 0)], [(0, 3), (4, 3)]],
}


def letters_as_lines(folder: Path) -> Sheet:
    s = Sheet(folder, "EX-07", "Letters as lines")
    c = s.canvas
    c.rect(20, 20, WIDTH - 40, HEIGHT - 40)
    c.rect(200, 250, 300, 150)
    for x, y, text in ((350, 440, "80"), (350, 200, "25"), (600, 300, "40")):
        c.line(x - 60, y, x + 60, y)
        c.line(x - 60, y - 8, x - 60, y + 8)
        c.line(x + 60, y - 8, x + 60, y + 8)
        for i, digit in enumerate(text):
            left = x - SIZE / 2 - 2 + 6 * i
            s.lines(*[[(left + a, y + 4 + b) for a, b in points] for points in STROKES[digit]])
        s.answer((x - 8, y + 3, x + 8, y + 11), text, kind="length", size=text)
    s.remarks.append("No unit is printed. The sheet was made in mm")
    return s


SHEETS: list[Callable[[Path], Sheet]] = [sizes, holes, frames, hard, turned, letters_as_lines]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("folder", nargs="?", type=Path, default=PRACTICE)
    folder = p.parse_args(argv).folder
    folder.mkdir(parents=True, exist_ok=True)
    for draw in SHEETS:
        sheet = draw(folder)
        target = folder / f"{sheet.name}.json"
        if target.exists() and json.loads(target.read_text(encoding="utf-8"))["checked"]["status"] == "confirmed":
            print(f"{sheet.name}: a person confirmed this answer. Delete it first to make it again")
            continue
        doc = sheet.save()
        target.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{sheet.name}: {len(doc['callouts'])} callouts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
