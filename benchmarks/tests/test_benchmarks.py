# SPDX-License-Identifier: Apache-2.0
"""Run from the top folder: python -m unittest discover benchmarks/tests"""

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "benchmarks"))

import check_page  # noqa: E402
import pdf_text  # noqa: E402
import score  # noqa: E402

PRACTICE = ROOT / "benchmarks" / "practice"
SCHEMA = json.loads((ROOT / "specs" / "drawing-doc.schema.json").read_text(encoding="utf-8"))


def example():
    return json.loads((PRACTICE / "EX-01.json").read_text(encoding="utf-8"))


def run(tool, *args):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = tool.main([str(a) for a in args])
    return code, out.getvalue()


class Format(unittest.TestCase):
    def setUp(self):
        self.check = jsonschema.Draft202012Validator(SCHEMA)

    def test_every_answer_file_follows_the_format(self):
        for file in PRACTICE.glob("*.json"):
            self.check.validate(json.loads(file.read_text(encoding="utf-8")))

    def test_a_number_must_be_text(self):
        doc = example()
        doc["callouts"][0]["size"] = 80.0
        self.assertFalse(self.check.is_valid(doc))

    def test_one_limit_alone_is_refused(self):
        doc = example()
        del doc["callouts"][1]["lower"]
        self.assertFalse(self.check.is_valid(doc))

    def test_confirmed_needs_a_name_and_a_date(self):
        doc = example()
        doc["checked"] = {"status": "confirmed"}
        self.assertFalse(self.check.is_valid(doc))


class Scoring(unittest.TestCase):
    def setUp(self):
        self.answer, self.read = example(), example()

    def counts(self):
        return score.compare(self.answer, self.read)[0]

    def test_all_right(self):
        self.assertEqual(self.counts()["size", "right"], 9)

    def test_25_is_not_25_point_0(self):
        self.read["callouts"][0]["size"] = "80"
        self.assertEqual(self.counts()["size", "wrong, not flagged"], 1)

    def test_a_flag_is_counted_apart(self):
        self.read["callouts"][0].update(size="60.0", flags=["unclear digit"])
        self.assertEqual(self.counts()["size", "wrong, flagged"], 1)

    def test_lost_tolerance_is_wrong(self):
        del self.read["callouts"][1]["upper"], self.read["callouts"][1]["lower"]
        self.assertEqual(self.counts()["size", "wrong, not flagged"], 1)

    def test_a_miss_is_hidden_until_the_reader_shows_it(self):
        lost = self.read["callouts"].pop(0)
        self.assertEqual(self.counts()["size", "missed, hidden"], 1)
        self.read["not_read"] = [{"page": 1, "box": lost["box"], "reason": "no text"}]
        self.assertEqual(self.counts()["size", "missed, shown"], 1)

    def test_an_invented_size_is_counted(self):
        self.read["callouts"].append({"page": 1, "box": [0, 0, 5, 5], "text": "99", "kind": "length", "size": "99"})
        self.assertEqual(self.counts()["size", "not on the drawing"], 1)

    def test_right_number_in_the_wrong_place_does_not_count(self):
        self.read["callouts"][0]["box"] = [700, 500, 720, 510]
        n = self.counts()
        self.assertEqual((n["size", "missed, hidden"], n["size", "not on the drawing"]), (1, 1))

    def test_equal_sizes_are_each_counted_once(self):
        twin = copy.deepcopy(self.answer["callouts"][0])
        twin.update(id="EX-01-099", box=[10, 10, 30, 20])
        self.answer["callouts"].append(twin)
        self.assertEqual(self.counts()["size", "right"], 9)

    def test_a_reader_with_no_file_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "x.json").write_text(json.dumps({**self.read, "id": "OTHER"}), encoding="utf-8")
            code, text = run(score, PRACTICE, folder)
        self.assertEqual(code, 1)
        self.assertIn("NOT PASSED", text)

    def test_the_answers_pass_against_themselves(self):
        self.assertEqual(run(score, PRACTICE, PRACTICE)[0], 0)


class PdfText(unittest.TestCase):
    def test_example_drawing(self):
        _, text = run(pdf_text, PRACTICE, PRACTICE, "--missing")
        self.assertIn("10 of 10 callouts", text)
        self.assertIn("⌖  0 of 1", text)  # Drawn with lines, so the text does not hold it



class CheckPage(unittest.TestCase):
    def test_the_page_holds_the_answers_and_the_drawing(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "page.html"
            run(check_page, PRACTICE, PRACTICE, "-o", page)
            text = page.read_text(encoding="utf-8")
        data = json.loads(text.split('type="application/json">')[1].split("</script>")[0])
        self.assertEqual(data["docs"], [example()])
        self.assertTrue(data["img"]["EX-01_1"].startswith("data:image/png;base64,"))
        self.assertEqual(list(data["look"]), ["EX-01-009"])  # Its symbol is drawn, not text

    def test_text_in_an_answer_cannot_break_the_page(self):
        with tempfile.TemporaryDirectory() as folder:
            doc = example()
            doc["notes"] = ["</script><script>alert(1)</script>"]
            (Path(folder) / "a.json").write_text(json.dumps(doc), encoding="utf-8")
            page = Path(folder) / "page.html"
            run(check_page, folder, PRACTICE, "-o", page)
            self.assertNotIn("<script>alert", page.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
