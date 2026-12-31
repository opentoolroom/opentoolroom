# SPDX-License-Identifier: Apache-2.0
"""Draws a sheet with frame, title block and callouts, and keeps the right answer of everything it draws.

The answer comes from what the caller says is printed, never from a reader.
"""

import hashlib
import math
from pathlib import Path
from typing import Any

from reportlab.pdfbase.pdfdoc import PDFDictionary, PDFName, PDFStream
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

FONT, SIZE = "Helvetica", 9
WIDTH, HEIGHT = 842, 595  # A4 across, in points
Point = tuple[float, float]

# Signs that Helvetica does not have: lines, circles and letters on a square of 1000. They become text in the PDF,
# as in the symbol font of a CAD program
CIRCLE = "circle"
SIGNS: dict[str, list[Any]] = {
    "⌖": [(CIRCLE, 500, 400, 260), [(80, 400), (920, 400)], [(500, -20), (500, 820)]],
    "⏥": [[(80, 150), (640, 150), (920, 650), (360, 650), (80, 150)]],
    "∥": [[(200, 0), (560, 800)], [(440, 0), (800, 800)]],
    "⏤": [[(80, 400), (920, 400)]],
    "○": [(CIRCLE, 500, 400, 380)],
    "⌭": [(CIRCLE, 500, 400, 230), [(100, 0), (430, 800)], [(570, 0), (900, 800)]],
    "↧": [[(220, 800), (780, 800)], [(500, 800), (500, 0)], [(300, 260), (500, 0), (700, 260)]],
    "⌴": [[(100, 700), (100, 50), (900, 50), (900, 700)]],
    "⌵": [[(100, 750), (500, 50), (900, 750)]],
    "Ⓜ": [(CIRCLE, 500, 350, 440), [(290, 90), (290, 610), (500, 250), (710, 610), (710, 90)]],
    "Ⓛ": [(CIRCLE, 500, 350, 440), [(370, 610), (370, 90), (690, 90)]],
}
CODES = {sign: 33 + i for i, sign in enumerate(SIGNS)}


def _add_sign_font(canvas: Canvas) -> None:
    """A font of the PDF itself (Type 3), so that no font file is needed."""
    doc = canvas._doc
    procs = {}
    for sign, shapes in SIGNS.items():
        ink = "1000 0 0 -100 1000 900 d1 60 w "
        for shape in shapes:
            points = _round(*shape[1:]) if shape[0] == CIRCLE else shape
            ink += " ".join(f"{x:.0f} {y:.0f} {'l' if i else 'm'}" for i, (x, y) in enumerate(points)) + " S "
        procs[f"s{CODES[sign]}"] = doc.Reference(PDFStream(content=ink))
    pairs = "".join(f"<{CODES[s]:02x}> <{ord(s):04x}>\n" for s in SIGNS)
    names = (
        "/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Signs def /CMapType 2 def\n"
        "1 begincodespacerange <00> <ff> endcodespacerange\n"
        f"{len(SIGNS)} beginbfchar\n{pairs}endbfchar\nendcmap end end\n"
    )
    last = 32 + len(SIGNS)
    font = PDFDictionary(
        {
            "Type": PDFName("Font"), "Subtype": PDFName("Type3"), "Name": PDFName("Signs"),
            "FontBBox": "[0 -100 1000 900]", "FontMatrix": "[0.001 0 0 0.001 0 0]", "Resources": "<< >>",
            "CharProcs": PDFDictionary(procs), "FirstChar": 33, "LastChar": last,
            "Widths": "[" + "1000 " * len(SIGNS) + "]",
            "Encoding": f"<< /Type /Encoding /Differences [33 {' '.join('/s' + str(c) for c in CODES.values())}] >>",
            "ToUnicode": doc.Reference(PDFStream(content=names)),
        }
    )  # fmt: skip
    doc.idToObject["BasicFonts"].dict["Signs"] = font


def _round(x: float, y: float, radius: float) -> list[Point]:
    turns = [2 * math.pi * i / 32 for i in range(33)]
    return [(x + radius * math.cos(t), y + radius * math.sin(t)) for t in turns]


def text_width(text: str, size: float = SIZE) -> float:
    return sum(size if c in SIGNS else stringWidth(c, FONT, size) for c in text)


class Sheet:
    """One PDF and its answer file. x and y are in points from the bottom left, as in PDF."""

    def __init__(self, folder: Path, name: str, title: str, tolerance: str = "") -> None:
        self.name, self.title, self.tolerance = name, title, tolerance
        self.pdf = folder / f"{name}_{title.lower().replace(' ', '_')}.pdf"
        self.canvas = Canvas(str(self.pdf), pagesize=(WIDTH, HEIGHT), invariant=1, pageCompression=0)
        self.canvas.setTitle(title)
        _add_sign_font(self.canvas)
        self.callouts: list[dict[str, Any]] = []
        self.notes: list[str] = []
        self.datums: list[str] = []
        self.remarks: list[str] = []
        self.pages = 0
        self._start_page()

    def _start_page(self) -> None:
        self.pages += 1
        self.canvas.setLineWidth(0.6)

    def next_page(self) -> None:
        self.canvas.showPage()
        self._start_page()

    def frame(self) -> None:
        """The border, and the title block in the lower right corner."""
        c = self.canvas
        c.rect(20, 20, WIDTH - 40, HEIGHT - 40)
        rows = [("TITLE", self.title), ("NUMBER", self.name), ("MATERIAL", "Steel S235"), ("SCALE", "NTS")]
        for i, (label, value) in enumerate(rows):
            y = 95 - 25 * i
            c.rect(572, y, 60, 25)
            c.rect(632, y, WIDTH - 20 - 632, 25)
            self.write(577, y + 9, label, 6)
            self.write(638, y + 8, value)

    def write(self, x: float, y: float, text: str, size: float = SIZE) -> float:
        """Prints text and returns where it ends."""
        for c in text:
            if c in SIGNS:
                self.canvas._code.append(f"BT /Signs {size} Tf 1 0 0 1 {x:.3f} {y:.3f} Tm <{CODES[c]:02x}> Tj ET")
            else:
                self.canvas.setFont(FONT, size)
                self.canvas.drawString(x, y, c)
            x += text_width(c, size)
        return x

    def note(self, y: float, text: str) -> None:
        self.write(40, y, text)
        self.notes.append(text)

    def answer(self, box: tuple[float, float, float, float], text: str, **fields: Any) -> None:
        """Notes a callout. The box is left, bottom, right, top on the page as it is drawn."""
        left, bottom, right, top = box
        place = [round(v, 1) for v in (left, HEIGHT - top, right, HEIGHT - bottom)]
        number = f"{self.name}-{len(self.callouts) + 1:03}"
        self.callouts.append({"id": number, "page": self.pages, "box": place, "text": text, **fields})

    def size(self, x: float, y: float, text: str, wide: float = 90, printed: str = "", **fields: Any) -> None:
        """A text over a dimension line with two arrows, centred at x."""
        c = self.canvas
        left, right = x - wide / 2, x + wide / 2
        c.line(left, y, right, y)
        for end, way in ((left, 1), (right, -1)):
            c.line(end, y - 14, end, y + 6)
            c.line(end, y, end + 6 * way, y + 2)
            c.line(end, y, end + 6 * way, y - 2)
        start = x - text_width(printed or text) / 2
        end = self.write(start, y + 4, printed or text)
        self.answer((start, y + 2, end, y + 11), text, **fields)

    def stacked(self, x: float, y: float, first: str, over: str, under: str, text: str, **fields: Any) -> None:
        """A size with an upper value over a lower one."""
        c = self.canvas
        c.line(x - 45, y, x + 45, y)
        for end, way in ((x - 45, 1), (x + 45, -1)):
            c.line(end, y - 14, end, y + 6)
            c.line(end, y, end + 6 * way, y + 2)
            c.line(end, y, end + 6 * way, y - 2)
        small = 6 if first else SIZE
        start = x - 16
        behind = self.write(start, y + 7, first) + 2 if first else start
        self.write(behind, y + 4 + small, over, small)
        end = self.write(behind, y + 3, under, small)
        self.answer((start, y + 2, end, y + 5 + 2 * small), text, **fields)

    def hole(self, x: float, y: float, *lines: str, printed: tuple[str, ...] = (), **fields: Any) -> None:
        """A small circle with a leader, and one or more lines of text on a shelf."""
        c = self.canvas
        c.circle(x, y, 8)
        shown = printed or lines
        wide = max(text_width(t) for t in shown)
        c.line(x + 6, y + 6, x + 26, y + 24)
        c.line(x + 26, y + 24, x + 32 + wide, y + 24)
        for i, line in enumerate(shown):
            self.write(x + 28, y + 28 + 11 * (len(shown) - 1 - i), line)
        box = (x + 28, y + 26, x + 28 + wide, y + 25 + 11 * len(shown))
        self.answer(box, " / ".join(lines), **fields)

    def cells(self, x: float, y: float, *cells: str, **fields: Any) -> None:
        """A GD&T frame."""
        start = x
        for cell in cells:
            wide = text_width(cell) + 8
            self.canvas.rect(x, y, wide, 15)
            self.write(x + 4, y + 4, cell)
            x += wide
        self.answer((start, y, x, y + 15), " ".join(cells), kind="gdt", **fields)

    def datum(self, x: float, y: float, letter: str) -> None:
        """A datum letter in a box, with a filled triangle on the edge above it."""
        c = self.canvas
        path = c.beginPath()
        path.moveTo(x - 5, y + 32)
        path.lineTo(x + 5, y + 32)
        path.lineTo(x, y + 24)
        path.close()
        c.drawPath(path, fill=1)
        c.line(x, y + 24, x, y + 15)
        c.rect(x - 7.5, y, 15, 15)
        self.write(x - 3, y + 4, letter)
        self.datums.append(letter)

    def lines(self, *lines: list[Point]) -> None:
        for points in lines:
            for a, b in zip(points, points[1:], strict=False):
                self.canvas.line(*a, *b)

    def save(self) -> dict[str, Any]:
        self.canvas.save()
        block = {}
        if self.name != "EX-07":  # Its letters are lines
            block = {"title": self.title, "number": self.name, "material": "Steel S235", "scale": "NTS"}
        if self.tolerance:
            block["general_tolerance"] = self.tolerance
        return {
            "format": "opentoolroom.drawing_doc",
            "format_version": "0.1.1",
            "id": self.name,
            "source": {"file": self.pdf.name, "sha256": hashlib.sha256(self.pdf.read_bytes()).hexdigest()},
            "checked": {"status": "draft", "drafted_by": "make_practice.py"},
            "unit": "mm",
            "pages": [{"page": i + 1, "width": WIDTH, "height": HEIGHT} for i in range(self.pages)],
            "title_block": block,
            "notes": self.notes,
            "datums": self.datums,
            "remarks": self.remarks,
            "callouts": self.callouts,
        }
