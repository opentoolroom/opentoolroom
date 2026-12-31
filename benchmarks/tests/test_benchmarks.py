# SPDX-License-Identifier: Apache-2.0
"""Run from the top folder: python -m unittest discover benchmarks/tests"""

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "benchmarks"))

import check_page  # noqa: E402
import pdf_text  # noqa: E402
import score  # noqa: E402

PRACTICE = ROOT / "benchmarks" / "practice"
EXAMPLE = PRACTICE / "EX-01.json"
SCHEMA = json.loads((ROOT / "specs" / "drawing-doc.schema.json").read_text(encoding="utf-8"))


def example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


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
        self.assertEqual(self.counts()["size", "invented, not flagged"], 1)
        self.read["callouts"][-1]["flags"] = ["far from the part"]
        self.assertEqual(self.counts()["size", "invented, flagged"], 1)

    def test_an_invented_size_fails_the_checkpoint_until_it_is_flagged(self):
        extra = {"id": "x", "page": 1, "box": [0, 0, 5, 5], "text": "99", "kind": "length", "size": "99"}
        self.read["callouts"].append(extra)
        for flags, code in (([], 1), (["far from the part"], 0)):
            extra["flags"] = flags
            with tempfile.TemporaryDirectory() as folder:
                (Path(folder) / "x.json").write_text(json.dumps(self.read), encoding="utf-8")
                self.assertEqual(run(score, EXAMPLE, folder)[0], code)

    def test_a_flag_on_a_right_value_is_reported(self):
        self.read["callouts"][0]["flags"] = ["unclear digit"]
        n = self.counts()
        self.assertEqual((n["size", "right"], n["size", "right, but flagged"]), (9, 1))

    def test_a_lost_modifier_makes_the_frame_wrong(self):  # T1.28
        frame = next(c for c in self.answer["callouts"] if c["kind"] == "gdt")
        copy_ = next(c for c in self.read["callouts"] if c["kind"] == "gdt")
        frame["modifiers"] = [{"sign": "Ⓜ", "on": "tolerance"}, {"sign": "Ⓛ", "on": "A"}]
        for read, right in (
            (None, 0),
            ([{"sign": "Ⓜ", "on": "A"}, {"sign": "Ⓛ", "on": "tolerance"}], 0),
            (frame["modifiers"][::-1], 1),
        ):
            copy_["modifiers"] = read
            n = self.counts()
            self.assertEqual((n["gdt", "right"], n["gdt", "wrong, not flagged"]), (right, 1 - right))

    def test_the_title_block_is_scored(self):
        read = self.read["title_block"]
        read["title"] = "Example  bracket"  # Only the spaces differ
        read["revision"] = "B"
        read["weight"] = "1 kg"
        del read["scale"]
        n, mistakes = score.compare_title(self.answer, self.read)
        found = [n["title", c] for c in score.TITLE]
        self.assertEqual(found, [7, 5, 1, 1, 1])
        self.assertEqual(len(mistakes), 3)
        self.assertAlmostEqual(score.f1(n, "title"), 10 / 14)

    def test_an_answer_without_a_title_block_is_named_and_not_scored(self):
        self.answer["title_block"] = {}
        with tempfile.TemporaryDirectory() as folder:
            for name, doc in (("a", self.answer), ("r", self.read)):
                (Path(folder) / f"{name}.json").write_text(json.dumps(doc), encoding="utf-8")
            text = run(score, Path(folder) / "a.json", Path(folder) / "r.json")[1]
        self.assertIn("1 of 1 answer files hold no title block", text)
        self.assertNotIn("Title block\n", text)

    def test_the_range_comes_from_whole_sheets(self):
        good, bad = Counter({("size", "printed"): 10, ("size", "right"): 10}), Counter({("size", "printed"): 10})
        self.assertEqual(score.spread([good, good, bad, bad], score.right_share, "size"), (0, 1))
        self.assertEqual(score.spread([good, good], score.right_share, "size"), (1, 1))
        self.assertIsNone(score.spread([good], score.right_share, "size"))

    def test_the_practice_drawing_gives_every_number(self):  # S1.3
        with tempfile.TemporaryDirectory() as folder:
            self.read["callouts"][0]["flags"] = self.read["callouts"][1]["flags"] = ["unclear digit"]
            self.read["not_read"] = [{"page": 1, "box": [0, 0, 841.89, 59.528], "reason": "no text"}]
            (Path(folder) / "x.json").write_text(json.dumps(self.read), encoding="utf-8")
            (Path(folder) / "times.csv").write_text("id,pages,seconds\nEX-01,1,2.50\nOTHER,1,99\n", encoding="utf-8")
            answers = Path(folder) / "answers"
            answers.mkdir()
            (answers / "x.json").write_text(json.dumps(self.answer), encoding="utf-8")
            code, text = run(score, answers, folder)
        self.assertEqual(code, 0)
        self.assertRegex(text, r"Title block\n  printed +7\n  right +7\n")
        self.assertRegex(text, r"carry a flag +20\.0%, limit 20%  OK")
        self.assertRegex(text, r"not read, on average +10\.0%, limit 5%  TOO HIGH")
        self.assertRegex(text, r"Slowest page +2\.5 s, limit 10 s  OK \(EX-01\)")
        self.assertIn("no range from one drawing", text)
        self.assertIn("up to about 30.0%", text)

    def test_saved_totals_hold_no_word_of_a_drawing(self):
        self.read["reader"] = {"name": "opentoolroom-core", "version": "0.0.1"}
        self.read["callouts"][0]["size"] = "81.0"
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "x.json").write_text(json.dumps(self.read), encoding="utf-8")
            results = Path(folder) / "results" / "0.0.1.json"
            for name in ("building", "unseen"):
                run(score, EXAMPLE, Path(folder) / "x.json", "--save", results, "--name", name)
            text = results.read_text(encoding="utf-8")
        found = json.loads(text)
        self.assertEqual(list(found), ["building", "unseen"])
        self.assertEqual((found["unseen"]["version"], found["unseen"]["hidden"]), ("0.0.1", 1))
        self.assertEqual(found["unseen"]["counts"]["size"]["right"], 8)
        for word in ("EX-01", "81.0", "bracket", "S235"):
            self.assertNotIn(word, text)

    def test_page_area_given_up_counts_overlap_once(self):
        page = {"page": 1, "width": 100, "height": 100}
        boxes = [[0, 0, 50, 50], [25, 0, 75, 50], [90, 90, 200, 200]]
        read = {"not_read": [{"page": 1, "box": b, "reason": ""} for b in boxes]}
        self.assertAlmostEqual(score.covered(read, page), 0.385)
        self.assertEqual(score.covered({}, page), 0)

    def test_right_number_in_the_wrong_place_does_not_count(self):
        self.read["callouts"][0]["box"] = [700, 500, 720, 510]
        n = self.counts()
        self.assertEqual((n["size", "missed, hidden"], n["size", "invented, not flagged"]), (1, 1))

    def test_equal_sizes_are_each_counted_once(self):
        twin = copy.deepcopy(self.answer["callouts"][0])
        twin.update(id="EX-01-099", box=[10, 10, 30, 20])
        self.answer["callouts"].append(twin)
        self.assertEqual(self.counts()["size", "right"], 9)

    def test_a_reader_with_no_file_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "x.json").write_text(json.dumps({**self.read, "id": "OTHER"}), encoding="utf-8")
            code, text = run(score, EXAMPLE, folder)
        self.assertEqual(code, 1)
        self.assertIn("NOT PASSED", text)

    def test_the_answers_pass_against_themselves(self):
        self.assertEqual(run(score, PRACTICE, PRACTICE)[0], 0)


class PdfText(unittest.TestCase):
    def test_example_drawing(self):
        _, text = run(pdf_text, EXAMPLE, PRACTICE, "--missing")
        self.assertIn("10 of 10 callouts", text)
        self.assertIn("⌖  0 of 1", text)  # Drawn with lines, so the text does not hold it



class CheckPage(unittest.TestCase):
    def test_the_page_holds_the_answers_and_the_drawing(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "page.html"
            run(check_page, EXAMPLE, PRACTICE, "-o", page)
            text = page.read_text(encoding="utf-8")
        data = json.loads(text.split('type="application/json">')[1].split("</script>")[0])
        self.assertEqual(data["docs"], [example()])
        self.assertTrue(data["img"]["EX-01_1"].startswith("data:image/png;base64,"))
        self.assertEqual(list(data["look"]), ["EX-01-009"])  # Its symbol is drawn, not text

    def test_a_second_reading_marks_only_what_differs(self):
        with tempfile.TemporaryDirectory() as folder:
            doc = example()
            wrong = doc["callouts"][0]
            wrong["size"] = wrong["text"] = "99"
            (Path(folder) / "EX-01.json").write_text(json.dumps(doc), encoding="utf-8")
            page = Path(folder) / "page.html"
            run(check_page, EXAMPLE, PRACTICE, "--read", folder, "-o", page)
            text = page.read_text(encoding="utf-8")
        look = json.loads(text.split('type="application/json">')[1].split("</script>")[0])["look"]
        self.assertEqual(list(look), [wrong["id"]])  # The drawn sign of 009 was read twice
        self.assertIn("The reader reads it as 99", look[wrong["id"]])

    def test_two_limits_with_the_same_sign_are_normal(self):
        def why(upper, lower):
            size = {"text": "14", "kind": "length", "size": "14", "box": [0, 0, 1, 1], "upper": upper, "lower": lower}
            return check_page.reasons(size, "14", [])

        for limits in (("+0.03", "+0.01"), ("-0.01", "-0.03"), ("+0.02", "0"), ("+0.1", "-0.1")):
            self.assertEqual(why(*limits), [])
        for limits in (("-0.03", "-0.01"), ("+0,01", "+0,03")):
            self.assertIn("below the lower limit", why(*limits)[0])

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
