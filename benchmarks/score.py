#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Score a reader against the right answers.

    python benchmarks/score.py ANSWERS READER_OUTPUT

Each one is a JSON file or a folder of JSON files in the DrawingDoc format.
Uses only the Python standard library.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

SIZES = {"length", "diameter", "radius", "angle", "thread", "chamfer"}
# Fields that carry the meaning of a callout. Text, position and scores do not.
VALUES = ("kind", "count", "size", "upper", "lower", "fit", "angle", "pitch", "drill",
          "depth", "depth_minimum", "through", "counterbore", "mark", "characteristic",
          "diameter_zone", "datums", "lay")
PASS_MARK = 90  # The roadmap's first checkpoint, in percent
NEAR = 12  # Points. Two boxes for the same callout are never further apart


def load(path):
    path = Path(path)
    found = {}
    for file in sorted(path.glob("*.json")) if path.is_dir() else [path]:
        data = json.loads(file.read_text(encoding="utf-8"))
        for doc in data["drawings"] if "drawings" in data else [data]:
            if doc["id"] in found:
                raise SystemExit(f"{doc['id']} is there twice in {path}")
            found[doc["id"]] = doc
    if not found:
        raise SystemExit(f"No JSON files in {path}")
    return found


def value(callout):
    """The meaning of a callout, with empty and false fields treated as missing."""
    return {k: callout[k] for k in VALUES if callout.get(k) not in (None, False, [], "")}


def gap(a, b):
    """Distance between two callouts' boxes in points, or None without boxes."""
    if a.get("page") != b.get("page"):
        return float("inf")
    if not a.get("box") or not b.get("box"):
        return None
    (al, at, ar, ab), (bl, bt, br, bb) = a["box"], b["box"]
    return max(0, bl - ar, al - br) + max(0, bt - ab, at - bb)


def pair(answers, read):
    """Join each answer to at most one reading: right ones first, then by place."""
    pairs, left = {}, set(range(len(read)))
    options = []
    for i, a in enumerate(answers):
        for j, r in enumerate(read):
            distance = gap(a, r)
            same = value(a) == value(r)
            if distance is None:
                if not same:
                    continue  # Without a position there is no way to say what it misread
                distance = NEAR
            limit = NEAR if same else 0
            if distance <= limit:
                centre = 0
                if a.get("box") and r.get("box"):
                    centre = sum(abs(p - q) for p, q in zip(a["box"], r["box"]))
                options.append((not same, distance, centre, i, j))
    for wrong, _, _, i, j in sorted(options):
        if i not in pairs and j in left:
            pairs[i] = (j, not wrong)
            left.discard(j)
    return pairs, left


def covered(output, page):
    """Share of one page that the reader gave up on, from 0 to 1."""
    boxes = [b["box"] for b in output.get("not_read", []) if b["page"] == page["page"]]
    boxes = [(max(0, l), max(0, t), min(page["width"], r), min(page["height"], b)) for l, t, r, b in boxes]
    area, edges = 0, sorted({x for l, _, r, _ in boxes for x in (l, r)})
    for left, right in zip(edges, edges[1:]):
        reached = 0
        for top, bottom in sorted((t, b) for l, t, r, b in boxes if l <= left and r >= right):
            area += (right - left) * max(0, bottom - max(top, reached))
            reached = max(reached, bottom)
    return area / (page["width"] * page["height"])


def compare(answer, output):
    """Count one drawing. Returns the counts and a list of mistakes."""
    n, mistakes = Counter(), []
    answers, read = answer["callouts"], output["callouts"] if output else []
    not_read = output.get("not_read", []) if output else []
    pairs, extra = pair(answers, read)

    def group(callout):
        return "size" if callout["kind"] in SIZES else callout["kind"]

    for i, a in enumerate(answers):
        g = group(a)
        n[g, "printed"] += 1
        if i in pairs:
            j, right = pairs[i]
            if right:
                n[g, "right"] += 1
                n[g, "right, but flagged"] += bool(read[j].get("flags"))
                continue
            flagged = bool(read[j].get("flags"))
            n[g, "wrong, flagged" if flagged else "wrong, not flagged"] += 1
            mistakes.append((a["id"], a["text"], "read as " + read[j]["text"] + ("" if flagged else ", NOT FLAGGED")))
        else:
            shown = any(gap(a, place) == 0 for place in not_read)
            n[g, "missed, shown" if shown else "missed, hidden"] += 1
            mistakes.append((a["id"], a["text"], "not read" if shown else "MISSED WITHOUT SAYING SO"))
    for j in sorted(extra):
        flagged = bool(read[j].get("flags"))
        n[group(read[j]), "invented, flagged" if flagged else "invented, not flagged"] += 1
        mistakes.append(("", read[j]["text"], "is not on the drawing" + ("" if flagged else ", NOT FLAGGED")))
    return n, mistakes


def percent(part, whole):
    return f"{100 * part / whole:.1f}%" if whole else "-"


def f1(n, g):
    wrong = n[g, "wrong, flagged"] + n[g, "wrong, not flagged"]
    read = n[g, "right"] + wrong + n[g, "invented, flagged"] + n[g, "invented, not flagged"]
    total = n[g, "printed"] + read
    return f"{2 * n[g, 'right'] / total:.3f}" if total else "-"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("answers")
    p.add_argument("output")
    p.add_argument("--mistakes", action="store_true", help="list every mistake")
    args = p.parse_args(argv)
    answers, outputs = load(args.answers), load(args.output)

    total, given_up = Counter(), []
    for name, answer in sorted(answers.items()):
        n, mistakes = compare(answer, outputs.get(name))
        total += n
        if name in outputs:
            given_up += [(covered(outputs[name], page), name, page["page"]) for page in answer["pages"]]
        print(f"{name}: {n['size', 'right']} of {n['size', 'printed']} sizes right"
              + ("" if name in outputs else ", the reader gave no file"))
        if args.mistakes:
            for where, text, what in mistakes:
                print(f"    {where or '-':10} {text}  ->  {what}")

    columns = ["printed", "right", "right, but flagged", "wrong, flagged", "wrong, not flagged",
               "missed, shown", "missed, hidden", "invented, flagged", "invented, not flagged"]
    print()
    for g in ["size", "gdt", "surface_finish", "hardware"]:
        if not any(total[g, c] for c in columns):
            continue
        print({"size": "Sizes", "gdt": "GD&T frames", "surface_finish": "Surface finish", "hardware": "Hardware"}[g])
        for c in columns:
            print(f"  {c:22} {total[g, c]:5}  {percent(total[g, c], total[g, 'printed']) if 'invented' not in c else ''}".rstrip())
        print(f"  {'F1':22} {f1(total, g):>5}")

    if given_up:
        most, name, page = max(given_up)
        print(f"Page area marked as not read: {100 * sum(g[0] for g in given_up) / len(given_up):.1f}% on average, "
              f"at most {100 * most:.1f}% ({name}, page {page})")

    drafts = [k for k, d in answers.items() if d.get("checked", {}).get("status") != "confirmed"]
    if drafts:
        print(f"\nNote: {len(drafts)} of {len(answers)} answer files are drafts that no person has confirmed.")
    hidden = sum(v for (_, c), v in total.items() if c in ("missed, hidden", "wrong, not flagged", "invented, not flagged"))
    printed, right = total["size", "printed"], total["size", "right"]
    passed = printed > 0 and 100 * right >= PASS_MARK * printed and not hidden
    print(f"\nFirst checkpoint ({PASS_MARK}% of sizes right and no hidden mistake): {'PASSED' if passed else 'NOT PASSED'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
