# SPDX-License-Identifier: Apache-2.0
"""The child process that opens the file. Writes one line of JSON for each page."""

import json
import sys
from typing import Any

import pypdfium2 as pdfium
import pypdfium2.raw as raw

from .characters import PageView, read_characters
from .memory import limit_memory
from .page import read_page
from .shapes import read_strokes

ERRORS = {
    raw.FPDF_ERR_PASSWORD: "the file is protected with a password. Save a copy without one and try again.",
    raw.FPDF_ERR_SECURITY: "the file uses a kind of protection that cannot be opened.",
}


def tell(**message: Any) -> None:
    print(json.dumps(message), flush=True)


def read(path: str, limits: dict[str, Any]) -> None:
    try:
        pdf = pdfium.PdfDocument(path)
    except pdfium.PdfiumError:
        tell(error=ERRORS.get(raw.FPDF_GetLastError(), "the file is damaged and cannot be opened."))
        return
    if not len(pdf):
        tell(error="the file has no pages.")
        return
    if len(pdf) > limits["pages"]:
        tell(error=f"the file has {len(pdf)} pages. The limit is {limits['pages']}.")
        return
    for i in range(len(pdf)):
        try:
            page = pdf[i]
        except pdfium.PdfiumError:
            tell(error=f"page {i + 1} is damaged and cannot be opened.")
            return
        view = PageView(page)
        place = {"page": i + 1, "width": view.width, "height": view.height}
        if max(view.width, view.height) > limits["page_side"]:
            metres = max(view.width, view.height) / 72 * 0.0254
            tell(**place, groups=[], problem=f"The page is {metres:.1f} m long, which is too large.")
            continue
        try:
            _read_page(page, view, place)
        except MemoryError:
            raise
        except Exception as error:  # The other pages can still be read
            problem = (
                f"The reader stopped here because of a mistake of its own ({type(error).__name__}). Please report it."
            )
            tell(**place, groups=[], problem=problem)
        page.close()
    tell(done=True)


def _read_page(page: Any, view: PageView, place: dict[str, Any]) -> None:
    characters = read_characters(page, view)
    if not any(c.text.strip() for c in characters):
        empty = not raw.FPDFPage_CountObjects(page)
        reason = "The page is empty." if empty else "The page holds no text, only lines or pictures. It needs AI."
        tell(**place, groups=[], problem=reason)
        return
    reading = read_page(characters, read_strokes(page, view), view.width, view.height)
    tell(
        **place,
        groups=[
            {"text": g.text, "box": g.box, "angle": g.angle, "size": g.size, "boxed": g.boxed} for g in reading.groups
        ],
        callouts=reading.callouts,
        not_read=reading.not_read,
        notes=reading.notes,
        datums=reading.datums,
        title_block=reading.title_block,
        left_out=reading.left_out,
    )


if __name__ == "__main__":
    settings = json.loads(sys.argv[2])
    limit_memory(settings["memory_mb"])
    read(sys.argv[1], settings)
