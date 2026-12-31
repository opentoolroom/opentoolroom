# SPDX-License-Identifier: AGPL-3.0-only
"""The command, from a PDF to the saved files."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook
from reportlab.pdfgen.canvas import Canvas

from opentoolroom.cli import main
from opentoolroom_core import read_drawing
from opentoolroom_packs import check_drawing

NAME = "Ø part हिन्दी 1.pdf"  # T1.16


def pdf(folder: Path, *texts: str, name: str = NAME) -> Path:
    file = folder / name
    canvas = Canvas(str(file), pagesize=(842, 595))
    canvas.setFont("Helvetica", 12)
    canvas.drawString(100, 500, "GENERAL TOLERANCES ISO 2768-1:1989-m, ALL SIZES IN MM")
    for i, text in enumerate(texts):
        canvas.drawString(100, 100 + 40 * i, text)
        canvas.line(90, 96 + 40 * i, 200, 96 + 40 * i)
    canvas.save()
    return file


def rows(file: Path, sheet: str = "Values") -> list[dict[str, object]]:
    head, *rest = load_workbook(file)[sheet].iter_rows(values_only=True)
    return [dict(zip(head, row, strict=True)) for row in rest]


def test_version(capsys):
    with pytest.raises(SystemExit) as end:
        main(["--version"])
    assert end.value.code == 0
    assert capsys.readouterr().out.startswith("opentoolroom 0.0.1")


def test_a_drawing_becomes_an_excel_sheet_and_a_json_file(tmp_path, capsys):
    file = pdf(tmp_path, "25.0", "Ø25 H7", "30 ±0.1", "2x45°", "(40)")
    assert main(["read", str(file)]) == 0
    said = capsys.readouterr().out
    assert f"{NAME}, 1 page, A4, mm" in said
    assert "5 values read, 0 need a look, 0 places not read" in said
    assert "An engineer must check" in said
    found = {r["Callout as printed"]: r for r in rows(file.with_suffix(".xlsx"))}
    assert found["25.0"]["Size"] == "25.0"  # T1.14: text, so nothing can shorten it
    assert (found["25.0"]["Low limit"], found["25.0"]["High limit"]) == (24.8, 25.2)
    assert (found["Ø25 H7"]["Low limit"], found["Ø25 H7"]["High limit"]) == (25, 25.021)
    assert found["30 ±0.1"]["Upper"] == "+0.1"
    assert found["(40)"]["Kind"] == "length, reference"
    drawing = json.loads(file.with_suffix(".json").read_text(encoding="utf-8"))
    assert [c["text"] for c in drawing["callouts"]] == ["(40)", "2x45°", "30 ±0.1", "Ø25 H7", "25.0"]
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        [NAME, NAME.replace(".pdf", ".xlsx"), NAME.replace(".pdf", ".json")]
    )


def test_text_never_becomes_a_formula(tmp_path):  # T1.13
    file = pdf(tmp_path, '=HYPERLINK("http://example.com") PAINT', "@SUM(A1) PAINT BLACK", "+1+cmd PAINT RED")
    main(["read", str(file)])
    book = load_workbook(file.with_suffix(".xlsx"))
    cells = [c for sheet in book for row in sheet.iter_rows() for c in row if c.value is not None]
    assert any(str(c.value).startswith("=HYPERLINK") for c in cells)
    assert not [c for c in cells if c.data_type == "f"]


def test_same_file_twice_gives_the_same_json(tmp_path):  # T1.15
    file = pdf(tmp_path, "25.0", "Ø25 H7")
    for folder in ("a", "b"):
        assert main(["read", str(file), "--json-only", "-o", str(tmp_path / folder)]) == 0
    name = NAME.replace(".pdf", ".json")
    assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()
    assert not list(tmp_path.glob("*/*.xlsx"))


def test_a_sheet_with_corrections_is_not_replaced(tmp_path, capsys):
    file = pdf(tmp_path, "25.0")
    sheet = file.with_suffix(".xlsx")
    sheet.write_bytes(b"corrected by hand")
    assert main(["read", str(file)]) == 1
    assert "--overwrite" in capsys.readouterr().out
    assert sheet.read_bytes() == b"corrected by hand"
    assert main(["read", str(file), "--overwrite"]) == 0
    assert rows(sheet)


def test_a_folder_goes_on_after_a_bad_file(tmp_path, capsys):
    pdf(tmp_path, "25.0", name="a.pdf")
    (tmp_path / "b.pdf").write_text("no drawing")
    pdf(tmp_path, "26.0", name="c.PDF")
    assert main(["read", str(tmp_path)]) == 1
    assert "b.pdf is not a PDF file" in capsys.readouterr().out
    assert sorted(p.name for p in tmp_path.glob("*.xlsx")) == ["a.xlsx", "c.xlsx"]


def test_strict_returns_a_code_when_something_needs_a_look(tmp_path):
    block = ("TITLE: PLATE", "DWG NO.HL-01", "REV: A", "MATERIAL: S235", "THIRD ANGLE PROJECTION")
    clean = pdf(tmp_path, "25.0", *block, name="clean.pdf")
    doubt = pdf(tmp_path, "25.0", "1/4-20 UNC", "M8x1.5", name="doubt.pdf")
    assert main(["read", str(clean), "--strict"]) == 0
    assert main(["read", str(doubt), "--strict"]) == 3
    assert main(["read", str(doubt), "--overwrite"]) == 0
    assert "no pitch" in str(rows(doubt.with_suffix(".xlsx"))[0]["What to check"])
    assert len(rows(doubt.with_suffix(".xlsx"), "Not read")) == 1


def test_nothing_is_left_behind_when_saving_fails(tmp_path, monkeypatch, capsys):
    file = pdf(tmp_path, "25.0")

    def broken(drawing, path):
        path.write_bytes(b"half")
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("opentoolroom_core.command.write_excel", broken)
    assert main(["read", str(file)]) == 1
    assert "No space left" in capsys.readouterr().out
    assert [p.name for p in tmp_path.iterdir()] == [NAME]


def test_missing_file_and_empty_folder(tmp_path, capsys):
    assert main(["read", str(tmp_path / "nothing.pdf")]) == 1
    assert main(["read", str(tmp_path)]) == 1
    assert "no PDF file" in capsys.readouterr().out


def test_python_and_the_command_give_the_same(tmp_path):  # T1.39
    file = pdf(tmp_path, "Ø25 H7", "M8x1.5", "1/4-20 UNC")
    main(["read", str(file)])
    saved = json.loads(file.with_suffix(".json").read_text(encoding="utf-8"))
    drawing = read_drawing(file, check=check_drawing)
    assert drawing.record == saved
    assert [(c.text, c.flags) for c in drawing.callouts] == [(c["text"], c.get("flags", [])) for c in saved["callouts"]]
    assert [(p.page, list(p.box), p.reason) for p in drawing.not_read] == [
        (p["page"], p["box"], p["reason"]) for p in saved["not_read"]
    ]
    assert drawing.not_read and any(c.flags for c in drawing.callouts)


def test_the_core_alone_gives_the_same_result(tmp_path):
    file = pdf(tmp_path, "25.0", "Ø25 H7")
    main(["read", str(file), "--json-only", "-o", str(tmp_path / "app")])
    core = [sys.executable, "-m", "opentoolroom_core", "read", str(file), "--json-only", "-o", str(tmp_path / "core")]
    subprocess.run(core, check=True, capture_output=True)
    name = NAME.replace(".pdf", ".json")
    assert (tmp_path / "app" / name).read_bytes() == (tmp_path / "core" / name).read_bytes()


@pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice is not installed")
def test_a_size_survives_opening_and_saving_in_libreoffice(tmp_path):  # T1.14
    file = pdf(tmp_path, "25.0", name="part.pdf")
    main(["read", str(file)])
    subprocess.run(
        ["soffice", f"-env:UserInstallation={(tmp_path / 'profile').as_uri()}", "--headless", "--convert-to", "xlsx",
         "--outdir", str(tmp_path / "saved"), str(tmp_path / "part.xlsx")],
        check=True, capture_output=True, timeout=60,
    )  # fmt: skip
    assert rows(tmp_path / "saved" / "part.xlsx")[0]["Size"] == "25.0"
