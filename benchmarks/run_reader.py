#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run the reader on a folder of drawings and save one DrawingDoc file for each.

    python benchmarks/run_reader.py DRAWINGS_FOLDER OUTPUT_FOLDER --answers ANSWERS

With --answers, only the drawings that have an answer are read, under its id, so
that score.py can compare the two folders.

The time for each file goes into times.csv, which score.py reads. Four files are read
at the same time, so one file alone is a little faster.

With --totals nothing is saved and only counts are printed, never a word from a
drawing. Use it for drawings that nobody should see before their answers exist.
"""

import argparse
import csv
import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from opentoolroom_core import CannotRead, read_document
from opentoolroom_packs import check_drawing
from score import covered, load


def totals(files: list[Path]) -> int:
    n: Counter[str] = Counter()
    flags: Counter[str] = Counter()
    places: Counter[str] = Counter()
    area, slowest = [], 0.0
    for file in files:
        start = time.monotonic()
        try:
            doc = check_drawing(read_document(file))
        except CannotRead:
            n["not opened"] += 1
            continue
        slowest = max(slowest, (time.monotonic() - start) / len(doc["pages"]))
        n["opened"] += 1
        n["pages"] += len(doc["pages"])
        n["values"] += len(doc["callouts"])
        n["values with a flag"] += sum(bool(c.get("flags")) for c in doc["callouts"])
        n["places not read"] += len(doc["not_read"])
        n["files without any value"] += not doc["callouts"]
        n["files where no unit was found"] += any("No unit" in r for r in doc["remarks"])
        flags.update(f for c in doc["callouts"] for f in c.get("flags", []))
        places.update(p["reason"] for p in doc["not_read"])
        area += [covered(doc, page) for page in doc["pages"]]
    for name, count in n.items():
        print(f"{name:32} {count}")
    print(f"{'page area not read, average':32} {100 * sum(area) / max(1, len(area)):.1f}%")
    print(f"{'slowest page':32} {slowest:.1f} s")
    for title, counts in (("Flags", flags), ("Reasons for not read", places)):
        print(title)
        for reason, count in counts.most_common():
            print(f"  {count:4}  {reason}")
    print("These are counts. They do not say how many values are right.")
    return 1 if n["not opened"] else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("drawings")
    p.add_argument("output", nargs="?")
    p.add_argument("--answers")
    p.add_argument("--totals", action="store_true", help="print counts only and save nothing")
    args = p.parse_args(argv)
    if args.totals:
        return totals(sorted(Path(args.drawings).rglob("*.pdf")))
    if not args.output:
        p.error("name a folder for the output, or use --totals")
    names = {d["source"]["file"]: i for i, d in load(args.answers).items()} if args.answers else None
    files = sorted(f for f in Path(args.drawings).rglob("*.pdf") if names is None or f.name in names)
    Path(args.output).mkdir(parents=True, exist_ok=True)

    times = []

    def read(file: Path) -> str | None:
        start = time.monotonic()
        try:
            doc = check_drawing(read_document(file))
        except CannotRead as error:
            return str(error)
        seconds = time.monotonic() - start
        if names:
            doc["id"] = names[file.name]
        times.append((doc["id"], len(doc["pages"]), f"{seconds:.2f}"))
        target = Path(args.output) / f"{doc['id']}.json"
        target.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        return None

    with ThreadPoolExecutor(4) as pool:  # The work happens in separate processes
        problems = [p for p in pool.map(read, files) if p]
    with (Path(args.output) / "times.csv").open("w", encoding="utf-8", newline="") as rows:
        csv.writer(rows).writerows([("id", "pages", "seconds"), *sorted(times)])
    for problem in problems:
        print(problem)
    print(f"{len(files) - len(problems)} of {len(files)} files read")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
