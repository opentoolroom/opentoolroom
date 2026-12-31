#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""List drawings of a collection that were never used, so that a test stays fair.

    python benchmarks/pick_drawings.py MANIFEST.csv USED.csv
    python benchmarks/pick_drawings.py MANIFEST.csv USED.csv --made-with AutoCAD --count 5

MANIFEST has the columns ID, PDF, Project, "Made with", Pages and SHA1. USED has
the columns id, project and sha1. One used drawing blocks its whole project and
every other project of the same owner, because they share a title block and a
style. Opens no drawing. Uses only the Python standard library.
"""

import argparse
import csv
import random
import re
import sys


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def owner(project):
    return project.partition("/")[0].strip().lower()


def unused(manifest, used):
    """Drawings whose owner, number and content were never used."""
    owners = {owner(u["project"]) for u in used if u["project"]}
    known = {u["id"] for u in used} | {u["sha1"] for u in used if u["sha1"]}
    return [r for r in manifest if owner(r["Project"]) not in owners and not {r["ID"], r["SHA1"]} & known]


def pick(rows, count, seed):
    """At most one drawing for each owner. The same seed gives the same choice."""
    mixed = sorted(rows, key=lambda r: r["ID"])
    random.Random(seed).shuffle(mixed)
    chosen = {}
    for row in mixed:
        chosen.setdefault(owner(row["Project"]), row)
    return list(chosen.values())[:count]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("manifest")
    p.add_argument("used")
    p.add_argument("--count", type=int, default=0, help="how many to list. Default: only the totals")
    p.add_argument("--made-with", default="", metavar="TEXT", help="only from this CAD program")
    p.add_argument("--name", default="", metavar="PATTERN", help="only file names that match, such as 'plate|bracket'")
    p.add_argument("--seed", type=int, default=1, help="another number gives another choice")
    args = p.parse_args(argv)
    manifest, used = load(args.manifest), load(args.used)
    free = unused(manifest, used)
    print(
        f"{len(manifest)} drawings, {len(used)} used, {len(manifest) - len(free)} blocked with their owners, "
        f"{len(free)} free from {len({owner(r['Project']) for r in free})} owners"
    )
    rows = [r for r in free if r["Pages"] == "1" and r.get("Probably computer-generated", "no") != "yes"]
    rows = [r for r in rows if args.made_with.lower() in r["Made with"].lower()]
    rows = [r for r in rows if re.search(args.name, r["PDF"].split("/")[-1], re.I)]
    for r in pick(rows, args.count, args.seed):
        print(f"{r['ID']}  {r['Project']}  {r['PDF'].split('/')[-1]}  {r['Made with']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
