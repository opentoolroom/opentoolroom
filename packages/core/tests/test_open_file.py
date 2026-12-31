# SPDX-License-Identifier: Apache-2.0
"""Files that are damaged, locked or built to do harm."""

import os
import time
from pathlib import Path

import pytest
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen.canvas import Canvas

from opentoolroom_core import CannotRead, Limits, read_pages
from opentoolroom_core.memory import used_memory


def pdf(path: Path, pages: int = 1, size: tuple[float, float] = (400, 300), text: str = "25.0", **more: object) -> Path:
    canvas = Canvas(str(path), pagesize=size, **more)
    for _ in range(pages):
        canvas.drawString(50, 50, text)
        canvas.showPage()
    canvas.save()
    return path


def raw_pdf(path: Path, content: bytes) -> Path:
    """One page with this content, without a table of places. pdfium finds the parts by itself."""
    path.write_bytes(
        b"%%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 400 300]/Contents 4 0 R"
        b"/Resources<</Font<</F 5 0 R>>>>>>endobj\n"
        b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
        b"4 0 obj<</Length %d>>stream\n%s\nendstream endobj\ntrailer<</Root 1 0 R>>\n" % (len(content), content)
    )
    return path


def test_not_a_pdf(tmp_path):
    file = tmp_path / "part.pdf"
    file.write_text("hello")
    with pytest.raises(CannotRead, match="not a PDF"):
        read_pages(file)


def test_missing_file_and_folder(tmp_path):
    for path in (tmp_path / "nothing.pdf", tmp_path):
        with pytest.raises(CannotRead):
            read_pages(path)


def test_cut_off_half_way(tmp_path):
    file = pdf(tmp_path / "part.pdf")
    file.write_bytes(file.read_bytes()[:300])
    with pytest.raises(CannotRead, match="damaged"):
        read_pages(file)


def test_password(tmp_path):
    file = pdf(tmp_path / "part.pdf", encrypt=StandardEncryption("secret"))
    with pytest.raises(CannotRead, match="password"):
        read_pages(file)


def test_too_many_pages(tmp_path):
    with pytest.raises(CannotRead, match="200 pages. The limit is 20"):
        read_pages(pdf(tmp_path / "part.pdf", pages=200))


def test_file_too_large(tmp_path):
    file = pdf(tmp_path / "part.pdf")
    with pytest.raises(CannotRead, match="The limit is 0 MB"):
        read_pages(file, Limits(file_mb=0))


def test_two_million_lines_stop_at_the_time_limit(tmp_path):
    lines = b"".join(b"%d %d m %d %d l S\n" % (i % 397, i % 293, i % 397 + 3, i % 293 + 2) for i in range(20_000))
    file = raw_pdf(tmp_path / "part.pdf", b"BT /F 12 Tf 50 50 Td (25.0) Tj ET\n" + lines * 100)
    start = time.monotonic()
    with pytest.raises(CannotRead, match="longer than 1 seconds|memory"):
        read_pages(file, Limits(file_mb=100, seconds_per_page=1))
    assert time.monotonic() - start < 20
    assert read_pages(pdf(tmp_path / "next.pdf"))[0].groups[0].text == "25.0"


def test_too_much_memory(tmp_path):
    with pytest.raises(CannotRead, match="memory"):
        read_pages(pdf(tmp_path / "part.pdf"), Limits(memory_mb=5))


def test_memory_of_this_process_is_known():
    assert used_memory(os.getpid()) > 1_000_000


def test_page_of_ten_metres_and_empty_page(tmp_path):
    (page,) = read_pages(pdf(tmp_path / "large.pdf", size=(28346, 300)))
    assert page.problem and "10.0 m" in page.problem
    (page,) = read_pages(raw_pdf(tmp_path / "empty.pdf", b""))
    assert page.problem == "The page is empty."


def test_a_page_of_lines_says_that_it_needs_ai(tmp_path):
    (page,) = read_pages(raw_pdf(tmp_path / "part.pdf", b"10 10 m 90 90 l S"))
    assert page.problem and "needs AI" in page.problem


def test_the_same_file_gives_the_same_result(tmp_path):
    file = pdf(tmp_path / "part.pdf", pages=3)
    assert read_pages(file) == read_pages(file)
