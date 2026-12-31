#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Score a reader against the right answers.

    python benchmarks/score.py ANSWERS READER_OUTPUT

Each one is a JSON file or a folder of JSON files in the DrawingDoc format.
Uses only the Python standard library.
"""

import argparse
import csv
import json
import platform
import random
import sys
from collections import Counter
from datetime import date
from pathlib import Path

SIZES = {"length", "diameter", "radius", "angle", "thread", "chamfer"}
# Fields that carry the meaning of a callout. Text, position and scores do not.
VALUES = ("kind", "count", "size", "upper", "lower", "fit", "angle", "pitch", "drill",
          "depth", "depth_minimum", "depth_upper", "depth_lower", "through", "counterbore", "countersink", "mark", "characteristic",
          "diameter_zone", "datums", "lay", "limits", "modifiers")
PASS_MARK = 90  # The roadmap's first checkpoint, in percent
MOST_FLAGGED = 20  # Percent of right values that may carry a flag
MOST_NOT_READ = 5  # Percent of the page area, on average
MOST_SECONDS = 10  # For one page
REPEATS = 2000  # Draws for the range
HIDDEN = ("wrong, not flagged", "missed, hidden", "invented, not flagged")
TITLE = ["printed", "right", "wrong", "missed", "invented"]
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
    found = {k: callout[k] for k in VALUES if callout.get(k) not in (None, False, [], "")}
    if "modifiers" in found:  # Their order says nothing, their place does
        found["modifiers"] = sorted((m["sign"], m["on"]) for m in found["modifiers"])
    return found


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


def compare_title(answer, output):
    """Count the title block. The format has no flags for it, so a wrong field is always silent."""
    n, mistakes = Counter(), []
    printed = answer["title_block"]
    read = output["title_block"] if output else {}
    for name in sorted({*printed, *read}):
        a, r = (" ".join(d.get(name, "").split()) for d in (printed, read))
        n["title", "printed"] += bool(a)
        if a == r:
            n["title", "right"] += bool(a)
            continue
        what = "missed" if not r else "wrong" if a else "invented"
        n["title", what] += 1
        mistakes.append((name, a or "-", f"read as {r}" if a and r else "not read" if a else f"{r} is not on the drawing"))
    return n, mistakes


def save(file, name, drawings, outputs, slowest):
    """Adds the totals of one set to a results file. It holds counts only, never a name or a value of a drawing."""
    file = Path(file)
    found = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    total = sum(drawings, Counter())
    versions = sorted({d.get("reader", {}).get("version", "unknown") for d in outputs.values()})
    found[name] = {
        "version": ", ".join(versions),
        "date": date.today().isoformat(),
        "computer": f"{platform.system()} {platform.machine()}, Python {platform.python_version()}",
        "drawings": len(drawings),
        "hidden": sum(v for (_, c), v in total.items() if c in HIDDEN),
        "seconds for the slowest page": round(slowest[0], 1) if slowest else None,
        "counts": {g: {c: v for (h, c), v in sorted(total.items()) if h == g and v} for g in sorted({g for g, _ in total})},
        "sizes right, 95% range": spread(drawings, right_share, "size"),
    }
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(found, indent=2) + "\n", encoding="utf-8")


def percent(part, whole):
    return f"{100 * part / whole:.1f}%" if whole else "-"


def f1(n, g):
    """One number from 0 to 1 for missed and wrong values together, or None when there is nothing to score."""
    read = n[g, "right"] + sum(v for (h, c), v in n.items() if h == g and c.startswith(("wrong", "invented")))
    total = n[g, "printed"] + read
    return 2 * n[g, "right"] / total if total else None


def right_share(n, g):
    return n[g, "right"] / n[g, "printed"] if n[g, "printed"] else None


def spread(drawings, measure, g):
    """The range of a score, 95%. Whole sheets are drawn at random with repeats, because mistakes on one belong together."""
    drawings = [n for n in drawings if any(h == g for h, _ in n)]
    if len(drawings) < 2:
        return None
    dice = random.Random(1)  # The same files always give the same range
    found = []
    for _ in range(REPEATS):
        total = Counter()
        for n in dice.choices(drawings, k=len(drawings)):
            for key, count in n.items():
                if key[0] == g:
                    total[key] += count
        found.append(measure(total, g))
    found = sorted(f for f in found if f is not None)
    return (found[int(0.025 * len(found))], found[int(0.975 * len(found))]) if found else None


def show(score, limits, scale=1, digits=3, unit=""):
    if score is None:
        return "-"
    text = f"{scale * score:.{digits}f}{unit}"
    if limits:
        return text + f"  (range {scale * limits[0]:.{digits}f} to {scale * limits[1]:.{digits}f}{unit})"
    return text + "  (no range from one drawing)"


def slowest_page(folder, names):
    """Seconds for one page of the slowest file, as run_reader.py wrote them, or None."""
    file = Path(folder) / "times.csv"
    if not file.is_file():
        return None
    with file.open(encoding="utf-8", newline="") as rows:
        times = [(float(r["seconds"]) / int(r["pages"]), r["id"]) for r in csv.DictReader(rows) if r["id"] in names]
    return max(times, default=None)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("answers")
    p.add_argument("output")
    p.add_argument("--mistakes", action="store_true", help="list every mistake")
    p.add_argument("--save", metavar="FILE", help="add the totals to a file, such as benchmarks/results/0.0.1.json")
    p.add_argument("--name", default="building", help="name of the set in that file. Default: building")
    args = p.parse_args(argv)
    answers, outputs = load(args.answers), load(args.output)

    total, given_up, drawings = Counter(), [], []
    for name, answer in sorted(answers.items()):
        n, mistakes = compare(answer, outputs.get(name))
        if answer["title_block"]:
            title, title_mistakes = compare_title(answer, outputs.get(name))
            n += title
            mistakes += title_mistakes
        total += n
        drawings.append(n)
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
        print(f"  {'Right':22} {show(right_share(total, g), spread(drawings, right_share, g), 100, 1, '%')}")
        print(f"  {'F1':22} {show(f1(total, g), spread(drawings, f1, g))}")
    if any(total["title", c] for c in TITLE):
        print("Title block")
        for c in TITLE:
            print(f"  {c:22} {total['title', c]:5}")
        print(f"  {'F1':22} {show(f1(total, 'title'), spread(drawings, f1, 'title'))}")

    empty = sum(not d["title_block"] for d in answers.values())
    if empty:
        print(f"{empty} of {len(answers)} answer files hold no title block. It is not scored there")

    print("\nLimits")

    def limit(name, number, most, unit, more=""):
        print(f"  {name:32} {number:5.1f}{unit}, limit {most}{unit}  {'OK' if number <= most else 'TOO HIGH'}{more}")

    all_right = sum(v for (g, c), v in total.items() if c == "right" and g != "title")
    if all_right:
        flagged = sum(v for (_, c), v in total.items() if c == "right, but flagged")
        limit("Right values that carry a flag", 100 * flagged / all_right, MOST_FLAGGED, "%")
    if given_up:
        most, name, page = max(given_up)
        limit("Page area not read, on average", 100 * sum(g[0] for g in given_up) / len(given_up), MOST_NOT_READ, "%",
              f", at most {100 * most:.1f}% ({name}, page {page})")
    slowest = slowest_page(args.output, answers)
    if slowest:
        limit("Slowest page", slowest[0], MOST_SECONDS, " s", f" ({slowest[1]})")
    else:
        print("  Time for one page was not measured. run_reader.py saves it in times.csv")

    drafts = [k for k, d in answers.items() if d.get("checked", {}).get("status") != "confirmed"]
    if drafts:
        print(f"\nNote: {len(drafts)} of {len(answers)} answer files are drafts that no person has confirmed.")
    if args.save:
        save(args.save, args.name, drawings, {k: v for k, v in outputs.items() if k in answers}, slowest)
    hidden = sum(v for (_, c), v in total.items() if c in HIDDEN)
    values = sum(v for (g, c), v in total.items() if c == "printed" and g != "title")
    if not hidden and values:
        print(f"\nNo hidden mistake in {values} callouts does not mean that there are none. "
              f"The real share can still be up to about {min(100, 300 / values):.1f}%.")
    printed, right = total["size", "printed"], total["size", "right"]
    passed = printed > 0 and 100 * right >= PASS_MARK * printed and not hidden
    print(f"\nFirst checkpoint ({PASS_MARK}% of sizes right and no hidden mistake): {'PASSED' if passed else 'NOT PASSED'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
