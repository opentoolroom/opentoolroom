#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Measure how many callouts are grouped exactly as in the right answers.

    python benchmarks/grouping.py ANSWERS DRAWINGS_FOLDER

This is only the first half of reading. It says nothing about parsed values.
With --pictures it also draws a box around each group, to check by eye.
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw

from opentoolroom_core.characters import UNREAD, PageView, read_characters
from opentoolroom_core.group import Group, group_page
from opentoolroom_core.shapes import read_strokes
from score import load

GOAL = 95  # Percent, from the release plan
SCALE = 2.5  # Pixels for one point
COLOURS = {"right": "#0a8f3c", "sign not read": "#d97706", "wrong": "#dc2626", "other": "#7c8db5"}


def plain(text: str) -> str:
    """Without spaces and line marks, which people type in different ways."""
    return re.sub(r"[\s/]", "", text)


def apart(a, b) -> float:
    return max(0, b[0] - a[2], a[0] - b[2]) + max(0, b[1] - a[3], a[1] - b[3])


def judge(callouts: list[dict], groups: list[Group]) -> tuple[dict[int, str], dict[int, str]]:
    """What became of each callout and of each group that belongs to one."""
    result: dict[int, str] = {}
    used: dict[int, str] = {}
    boxes = [g.box for g in groups]
    for verdict in ("right", "sign not read"):
        for i, c in enumerate(callouts):
            if i in result or not c["box"]:
                continue
            near = sorted((sum(abs(p - q) for p, q in zip(c["box"], b, strict=True)), j) for j, b in enumerate(boxes))
            for _, j in near:
                if j in used or apart(c["box"], boxes[j]) > 0:
                    continue
                printed = plain(groups[j].text)
                same = printed == plain(c["text"])
                if verdict == "sign not read":
                    pattern = "".join("." if s == UNREAD else re.escape(s) for s in printed)
                    same = UNREAD in printed and re.fullmatch(pattern, plain(c["text"])) is not None
                if same:
                    result[i] = used[j] = verdict
                    break
    for i, c in enumerate(callouts):
        if i not in result:
            result[i] = "wrong"
            for j, b in enumerate(boxes):
                if j not in used and c["box"] and apart(c["box"], b) == 0:
                    used[j] = "wrong"
    return result, used


def picture(page, groups: list[Group], used: dict[int, str], file: Path) -> None:
    image = page.render(scale=SCALE).to_pil().convert("RGB")
    image = Image.blend(image, Image.new("RGB", image.size, "white"), 0.35)
    draw = ImageDraw.Draw(image)
    for j, g in enumerate(groups):
        left, low, right, high = g.left - 1, g.low, g.right + 1, g.high
        corners = [g.way.page(p) for p in ((left, low), (right, low), (right, high), (left, high))]
        verdict = used.get(j, "other")
        line = [(x * SCALE, y * SCALE) for x, y in corners]
        draw.line([*line, line[0]], fill=COLOURS[verdict], width=2 if verdict == "other" else 4)
    image.save(file)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("answers")
    p.add_argument("drawings")
    p.add_argument("--mistakes", action="store_true", help="list every callout that is not grouped right")
    p.add_argument("--pictures", metavar="FOLDER", help="save each page with a coloured box around each group")
    args = p.parse_args(argv)
    files = {f.name: f for f in Path(args.drawings).rglob("*.pdf")}
    total: Counter[str] = Counter()
    for name, answer in sorted(load(args.answers).items()):
        pdf = pdfium.PdfDocument(files[answer["source"]["file"]])
        n: Counter[str] = Counter()
        for number in sorted({c["page"] for c in answer["callouts"]}):
            page = pdf[number - 1]
            view = PageView(page)
            groups = group_page(read_characters(page, view), read_strokes(page, view))
            callouts = [c for c in answer["callouts"] if c["page"] == number]
            result, used = judge(callouts, groups)
            n.update(result.values())
            if args.pictures:
                Path(args.pictures).mkdir(parents=True, exist_ok=True)
                picture(page, groups, used, Path(args.pictures) / f"{name}-{number}.png")
            if args.mistakes:
                for i, verdict in sorted(result.items()):
                    if verdict != "right":
                        box = callouts[i]["box"]
                        near = [g.text for g in groups if box and apart(box, g.box) == 0]
                        print(f"  {name} {callouts[i]['text']!r}: {verdict}, found {near}")
        total += n
        print(f"{name:8} {n['right']:4} of {n.total():3} right, {n['sign not read']} with a sign not read")
    exact = 100 * total["right"] / max(1, total.total())
    print(f"\nGrouped exactly: {total['right']} of {total.total()}, {exact:.1f}%. The goal is {GOAL}%")
    print(f"Grouped, but a drawn sign was not read: {total['sign not read']}")
    print(f"Grouped wrong: {total['wrong']}")
    return 0 if exact >= GOAL else 1


if __name__ == "__main__":
    sys.exit(main())
