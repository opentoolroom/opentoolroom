#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Test how much of the right answers is held as text inside the PDF files.

    python benchmarks/pdf_text.py ANSWERS DRAWINGS_FOLDER

It looks only inside each answer's box, so it says what a reader without AI
could reach. It does not say that a reader finds it.
"""

import argparse
import ctypes
import hashlib
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as raw

from score import load

# CAD symbol fonts keep a plain letter in the file and draw a symbol for it.
SYMBOL_FONTS = {
    "AIGDT": {
        "P": "Ø", "n": "Ø", "B": "±", "D": "⏊", "E": "⏥", "H": "∥", "I": "⌭",
        "K": "⌯", "L": "⌖", "T": "◎", "V": "⌰",
    },
}
SYMBOLS = "Ø±°⏊⏥∥⌭⌯⌖◎⌰⌴↧"
SAME = {"⌀": "Ø", "∅": "Ø", "ø": "Ø", "\x83": "°", "º": "°"}


def characters(page):
    """Every printed character with its box from the top left, after rotation."""
    text = page.get_textpage()
    left, bottom, _, _ = page.get_bbox()
    width, height = page.get_size()
    turn = page.get_rotation()
    out = []
    for i in range(text.count_chars()):
        char = chr(raw.FPDFText_GetUnicode(text, i))
        if not char.strip() or char in "\0\ufffe\uffff":
            continue
        name = ctypes.create_string_buffer(200)
        raw.FPDFText_GetFontInfo(text, i, name, 200, ctypes.c_int())
        font = name.value.decode("utf-8", "replace").split("+")[-1]
        char = SYMBOL_FONTS.get(font, {}).get(char, SAME.get(char, char))
        l, b, r, t = text.get_charbox(i, loose=True)
        x, y = (l + r) / 2 - left, (b + t) / 2 - bottom
        x, y = {0: (x, height - y), 90: (y, x), 180: (width - x, y), 270: (width - y, height - x)}[turn]
        out.append((x, y, char))
    return out


def inside(chars, box):
    left, top, right, bottom = box
    return "".join(c for x, y, c in chars if left - 1 <= x <= right + 1 and top - 1 <= y <= bottom + 1)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("answers")
    p.add_argument("drawings")
    p.add_argument("--missing", action="store_true", help="list what the PDF text does not hold")
    args = p.parse_args(argv)
    files = {f.name: f for f in Path(args.drawings).rglob("*.pdf")}
    total, by_symbol, lost = Counter(), defaultdict(Counter), []
    print(f"{'Drawing':16}{'Callouts':>9}{'Numbers in text':>17}{'Symbols in text':>17}")
    for name, doc in sorted(load(args.answers).items()):
        path = files.get(doc["source"]["file"])
        if not path:
            raise SystemExit(f"{doc['source']['file']} is not in {args.drawings}")
        if doc["source"].get("sha256") not in (None, hashlib.sha256(path.read_bytes()).hexdigest()):
            raise SystemExit(f"{path.name} is not the same file that the answers were made from")
        pdf = pdfium.PdfDocument(path)
        pages = {n["page"]: characters(pdf[n["page"] - 1]) for n in doc["pages"]}
        n = Counter()
        for c in doc["callouts"]:
            held = inside(pages[c["page"]], c["box"]) if c["box"] else ""
            numbers = re.findall(r"\d+(?:[.,]\d+)?", re.sub(r"(?<=\d)[xX](?=\d)", " ", c["text"]))
            n["callouts"] += 1
            if all(x in held for x in numbers):
                n["numbers"] += 1
            else:
                lost.append((c["id"], c["text"], "number"))
            for s in SYMBOLS:
                if s in c["text"]:
                    found = held.count(s) >= c["text"].count(s)
                    n["symbols"] += 1
                    n["symbols held"] += found
                    by_symbol[s][found] += 1
                    if not found:
                        lost.append((c["id"], c["text"], s))
        total += n
        print(f"{name:16}{n['callouts']:9}{n['numbers']:17}{n['symbols held']:11} of {n['symbols']}")
    print(f"\nNumbers held as text: {total['numbers']} of {total['callouts']} callouts, "
          f"{100 * total['numbers'] / max(1, total['callouts']):.1f}%")
    print(f"Symbols held as text: {total['symbols held']} of {total['symbols']}, "
          f"{100 * total['symbols held'] / max(1, total['symbols']):.1f}%")
    for s, c in by_symbol.items():
        print(f"  {s}  {c[True]} of {c[True] + c[False]}")
    if args.missing:
        for row in lost:
            print("  ".join(row))
    return 0


if __name__ == "__main__":
    sys.exit(main())
