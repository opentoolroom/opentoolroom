#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Make one offline web page for checking right answers against the drawings.

    python benchmarks/check_page.py ANSWERS DRAWINGS_FOLDER

A person opens the page, compares each value with the drawing, and saves the
result as my-answers.json. The page holds a picture of every drawing, so keep it
private unless the licence of each drawing lets you share it.
"""

import argparse
import base64
import hashlib
import io
import json
import sys
from pathlib import Path

import pypdfium2 as pdfium

from pdf_text import SYMBOLS, characters, inside
from score import load

HERE = Path(__file__).resolve().parent
NAMES = {"Ø": "diameter", "↧": "depth", "⌴": "counterbore", "±": "plus or minus", "°": "degree"}


def reasons(callout, held, datums):
    """Why a person must look at this value. An empty list means code found nothing."""
    out = []
    missing = [s for s in SYMBOLS if held.count(s) < callout["text"].count(s)]
    if missing:
        names = " and ".join(f"{s} ({NAMES[s]})" if s in NAMES else s for s in missing)
        out.append(f"The PDF holds no text for {names}. Check it on the drawing.")
    if callout.get("mark") == "boxed":
        out.append("Check that a box is printed around it.")
    if callout["kind"] == "gdt":
        if any(d not in held for d in callout["datums"]):
            out.append("Check the datum letters.")
        for d in callout["datums"]:
            if d not in datums:
                out.append(f"It refers to {d}, but {d} is not marked on the drawing.")
        if callout["characteristic"] == "position" and not callout["datums"]:
            out.append("No datum letter is given. Check that.")
    if callout.get("lay"):
        out.append("Check the lay sign.")
    if callout["kind"] == "hardware":
        out.append("This names a bought part, not a size.")
    if callout.get("upper", "+")[0] == callout.get("lower", "-")[0]:
        if float(callout["lower"].replace(",", ".")):
            out.append("Both limits have the same sign. Check that.")
    if not callout["box"]:
        out.append("It has no position. Find it on the drawing.")
    return out


def picture(page):
    scale = 2.6 if max(page.get_size()) < 1300 else 2.3
    image = page.render(scale=scale, grayscale=True).to_pil().convert("L").quantize(12)
    data = io.BytesIO()
    image.save(data, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(data.getvalue()).decode()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("answers")
    p.add_argument("drawings")
    p.add_argument("-o", "--output", type=Path, default=HERE / "private" / "check-drawings.html",
                   help="default: benchmarks/private/check-drawings.html, which Git ignores")
    args = p.parse_args(argv)
    files = {f.name: f for f in Path(args.drawings).rglob("*.pdf")}
    docs = [doc for _, doc in sorted(load(args.answers).items())]
    images, look = {}, {}
    for doc in docs:
        path = files.get(doc["source"]["file"])
        if not path:
            raise SystemExit(f"{doc['source']['file']} is not in {args.drawings}")
        if doc["source"].get("sha256") not in (None, hashlib.sha256(path.read_bytes()).hexdigest()):
            raise SystemExit(f"{path.name} is not the same file that the answers were made from")
        doc.setdefault("checked", {"status": "draft"})
        pdf = pdfium.PdfDocument(path)
        for info in doc["pages"]:
            page = pdf[info["page"] - 1]
            images[f"{doc['id']}_{info['page']}"] = picture(page)
            chars = characters(page)
            for c in doc["callouts"]:
                if c["page"] == info["page"]:
                    held = inside(chars, c["box"]) if c["box"] else ""
                    why = reasons(c, held, doc.get("datums", []))
                    if why:
                        look[c["id"]] = " ".join(why)
    key = hashlib.sha256("".join(d["id"] + d["source"].get("sha256", "") for d in docs).encode()).hexdigest()[:12]
    data = json.dumps({"key": key, "docs": docs, "img": images, "look": look}, ensure_ascii=False)
    page = (HERE / "check_page.html").read_text(encoding="utf-8").replace("__DATA__", data.replace("<", "\\u003c"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(page, encoding="utf-8")
    total = sum(len(d["callouts"]) for d in docs)
    print(f"{args.output}: {len(docs)} drawings, {total} values, {len(look)} to look at closely")
    return 0


if __name__ == "__main__":
    sys.exit(main())
