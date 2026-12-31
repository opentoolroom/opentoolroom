# SPDX-License-Identifier: Apache-2.0
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pick_drawings  # noqa: E402


def row(name, project, sha="", **more):
    return {"ID": name, "Project": project, "SHA1": sha or name, "PDF": f"x/{name}.pdf", "Made with": "", **more}


class PickDrawings(unittest.TestCase):
    rows = [row("1", "ann/a"), row("2", "ann/b"), row("3", "bob/c"), row("4", "bob/d"), row("5", "cat/e", "same")]

    def test_a_used_drawing_blocks_its_owner(self):
        free = pick_drawings.unused(self.rows, [{"id": "1", "project": "Ann/a", "sha1": ""}])
        self.assertEqual([r["ID"] for r in free], ["3", "4", "5"])

    def test_the_same_file_under_another_name_is_blocked(self):
        free = pick_drawings.unused(self.rows, [{"id": "ML-01", "project": "", "sha1": "same"}])
        self.assertNotIn("5", [r["ID"] for r in free])

    def test_one_for_each_owner_and_always_the_same(self):
        chosen = pick_drawings.pick(self.rows, 10, seed=1)
        self.assertEqual(len({pick_drawings.owner(r["Project"]) for r in chosen}), len(chosen))
        self.assertEqual(len(chosen), 3)
        self.assertEqual(chosen, pick_drawings.pick(self.rows[::-1], 10, seed=1))


if __name__ == "__main__":
    unittest.main()
