# SPDX-License-Identifier: Apache-2.0
"""read_drawing, and the examples in the folder READMEs."""

import json
import re
from dataclasses import fields
from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

from opentoolroom_core import Callout, CannotRead, read_drawing

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def bracket(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    canvas = Canvas(str(tmp_path / "bracket.pdf"), pagesize=(842, 595))
    for y, text in ((500, "25.0"), (400, "4x Ø5 THRU"), (300, "1/4-20 UNC")):
        canvas.drawString(100, y, text)
        canvas.line(90, y - 4, 200, y - 4)
    canvas.save()
    monkeypatch.chdir(tmp_path)
    return tmp_path / "bracket.pdf"


def test_values_come_as_attributes(bracket):
    drawing = read_drawing(bracket)
    assert [(c.text, c.size, c.count, c.through, c.upper) for c in drawing.callouts] == [
        ("25.0", "25.0", None, False, None),
        ("4x Ø5 THRU", "5", 4, True, None),
    ]
    assert [p.page for p in drawing.not_read] == [1]


def test_a_callout_has_every_field_of_the_data_format():
    schema = json.loads((ROOT / "specs" / "drawing-doc.schema.json").read_text(encoding="utf-8"))
    assert {f.name for f in fields(Callout)} == set(schema["$defs"]["callout"]["properties"])


def test_a_file_that_cannot_be_read(tmp_path):
    with pytest.raises(CannotRead, match=r"nothing\.pdf"):
        read_drawing(tmp_path / "nothing.pdf")


@pytest.mark.parametrize("readme", ["packages/core/README.md", "packs/general/README.md"])
def test_examples_in_the_readme_run(bracket, readme, capsys):
    examples = re.findall(r"```python\n(.*?)```", (ROOT / readme).read_text(encoding="utf-8"), re.S)
    assert examples
    for example in examples:
        exec(compile(example, readme, "exec"), {})
    if "print" in "".join(examples):
        assert "25.0 []" in capsys.readouterr().out
