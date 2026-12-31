# SPDX-License-Identifier: Apache-2.0
"""The whole reader with its checks on the public practice sheets. The numbers are those of the plan's test table."""

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from opentoolroom_core import Callout, Drawing, read_drawing
from opentoolroom_packs import check_drawing

BENCHMARKS = Path(__file__).resolve().parents[2] / "benchmarks"
PRACTICE = BENCHMARKS / "practice"
ANSWERS = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(PRACTICE.glob("*.json"))}
# What 0.0.1 cannot read yet. It must say so
NOT_READ = {
    "EX-05": {"45°30'", "16"},  # Minutes of an angle (T1.33), and a circle that is no Ø (T1.38)
    "EX-07": {"80", "25", "40"},  # Letters that are lines (T1.19)
}


def load(name: str) -> Any:
    sys.path.insert(0, str(BENCHMARKS))
    try:
        spec = importlib.util.spec_from_file_location(name, BENCHMARKS / f"{name}.py")
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(BENCHMARKS))


@pytest.fixture(scope="module")
def drawings() -> dict[str, Drawing]:
    return {n: read_drawing(PRACTICE / a["source"]["file"], check=check_drawing) for n, a in ANSWERS.items()}


def one(drawing: Drawing, text: str) -> Callout:
    (found,) = [c for c in drawing.callouts if c.text == text]
    return found


@pytest.mark.parametrize("name", ANSWERS)
def test_every_value_is_right_or_shown_as_not_read(drawings, name):
    score = load("score")
    counts, mistakes = score.compare(ANSWERS[name], drawings[name].record)
    assert {text for _, text, _ in mistakes} == NOT_READ.get(name, set())
    assert not [kind for (_, kind), count in counts.items() if count and kind in score.HIDDEN]
    assert score.compare_title(ANSWERS[name], drawings[name].record)[1] == []


@pytest.mark.parametrize(
    ("name", "text", "low", "high"),
    [
        ("EX-02", "30", "29.8", "30.2"),  # T1.9
        ("EX-02", "30 +0.1/-0.2", "29.8", "30.1"),  # T1.7
        ("EX-03", "Ø25 H7", "25.000", "25.021"),  # T1.2
        ("EX-03", "Ø25 g6", "24.980", "24.993"),  # T1.3
        ("EX-03", "Ø30 H7", "30.000", "30.021"),  # T1.4
        ("EX-03", "Ø30.5 H7", "30.500", "30.525"),
    ],
)
def test_calculated_limits(drawings, name, text, low, high):
    checks = one(drawings[name], text).checks
    assert checks and (checks["low"], checks["high"]) == (low, high)


@pytest.mark.parametrize(
    ("name", "text"), [("EX-02", "40"), ("EX-02", "(120)"), ("EX-02", "45°"), ("EX-04", "50")]
)  # T1.8, T1.10, T1.37 with the edition of 2026
def test_no_limits_where_none_are_known(drawings, name, text):
    assert one(drawings[name], text).checks is None


@pytest.mark.parametrize(
    ("name", "text", "says"),
    [
        ("EX-03", "M8x1.5", "no pitch of ISO 261"),  # T1.6
        ("EX-04", "∥ 0.1 C", "Datum C is not marked"),  # T1.27
        ("EX-04", "⏥ 0.06 A", "takes no datum"),  # T1.29
        ("EX-04", "⏤ 0.02 A", "takes no datum"),
        ("EX-04", "○ 0.03 A", "takes no datum"),
        ("EX-04", "⌭ 0.04 A", "takes no datum"),
    ],
)
def test_what_an_engineer_should_look_at(drawings, name, text, says):
    assert says in " ".join(one(drawings[name], text).flags)


def test_a_table_is_shown_and_gives_no_sizes(drawings):  # T1.36
    assert any("Tables" in place.reason for place in drawings["EX-05"].not_read)


def test_the_script_makes_exactly_these_sheets(tmp_path):
    load("make_practice").main([str(tmp_path)])
    made = {f.name: f for f in tmp_path.iterdir()}
    assert set(made) == {f.name for f in PRACTICE.iterdir() if not f.name.startswith("EX-01")}
    for name, file in made.items():
        if name.endswith(".pdf"):
            assert file.read_bytes() == (PRACTICE / name).read_bytes(), name
        else:  # A person may have confirmed the saved answer
            fresh, saved = json.loads(file.read_text(encoding="utf-8")), ANSWERS[file.stem]
            assert {**fresh, "checked": None} == {**saved, "checked": None}
