# SPDX-License-Identifier: Apache-2.0
"""Joins the parts of one callout that a CAD program printed with a wide gap between them."""

import re

from .cells import Ruling
from .characters import NUMBER, UNREAD
from .runs import Group, make, merge, take

COUNT = re.compile(r"\d{1,3}\s*[-xX×]")
THICKNESS = re.compile(r"T\s*=")
COUNTED = re.compile(rf"\s*(?:[ØMC⌴⌵]|S?R\s*[\d.,]|{NUMBER}\s*[xX×]\s*{NUMBER}\s*°|{NUMBER}\s*(?:THRU?\b|↧))")
BACK = r"\s*[-(（]?\s*BACK(?:\s*SIDE)?\s*[)）]?"
TOLERANCE = rf"\s*±\s*{NUMBER}|\s*[+-]?\s*{NUMBER}\s*/\s*[+-]?\s*{NUMBER}"
BEHIND = re.compile(rf"\s*(?:↧\s*)?(?:THRU?(?:\s+ALL)?|(?<=↧)\s*[\d.,]+(?:{TOLERANCE}|{BACK})?)\s*", re.I)
HOLE = re.compile(r"[ØM]\s*[\d.,]")


def join_counts(runs: list[Group]) -> list[Group]:
    """The count in front, as in 2- Ø3.5, the T= of a thickness, and the sign of a counterbore."""
    for count in [
        r
        for r in runs
        if re.search(r"[⌴⌵]\s*$", r.text) or (COUNT.fullmatch(r.text.strip()) or THICKNESS.fullmatch(r.text.strip()))
    ]:
        wanted = (
            re.compile(r"\s*Ø?\s*[.,]?\d")
            if count.text.rstrip()[-1:] in ("⌴", "⌵")
            else COUNTED
            if COUNT.fullmatch(count.text.strip())
            else re.compile(NUMBER)
        )

        def fits(other: Group, count: Group = count, wanted: re.Pattern[str] = wanted) -> float | None:
            gap = (other.left - count.right) / count.size
            return gap if wanted.match(other.text) and _level(count, other) and -0.1 < gap < 1.1 else None

        host = take([r for r in runs if r is not count], fits)
        if host:
            runs = [merge(count, host, f"{count.text.strip()} {host.text.strip()}") if r is host else r for r in runs]
            runs = [r for r in runs if r is not count]
    return runs


def join_ends(runs: list[Group]) -> list[Group]:
    """THRU or a depth behind a hole and its tolerance."""
    for end in [r for r in runs if BEHIND.fullmatch(r.text)]:

        def fits(other: Group, end: Group = end) -> float | None:
            gap = (end.left - other.right) / end.size
            # Behind two tolerances over each other it can stand between their lines
            half = re.search(r"\d/[+-]?[\d.,]+$", other.text) and 0 < end.baseline - other.baseline < 0.8 * other.size
            whole = HOLE.search(other.text) and "THR" not in other.text.rpartition(" / ")[2]
            far = 3 if re.fullmatch(r"\s*THRU?\s*", end.text) else 1.3
            return gap if whole and (half or _level(end, other)) and -0.3 < gap < far else None

        host = take([r for r in runs if r is not end], fits)
        if host:
            runs = [merge(host, end, f"{host.text.strip()} {end.text.strip()}") if r is host else r for r in runs]
            runs = [r for r in runs if r is not end]
    return runs


def part_ends(runs: list[Group]) -> list[Group]:
    """Parts a THRU from the lower tolerance in front of it."""
    result = []
    for run in runs:
        found = re.match(r"\s*(?:[+-]\s*[\d.,]+|0[.,]0+)\s*(?=THRU)", run.text)
        over = found and any(
            re.match(r"\s*[+-]\s*[.,]?\d", r.text)
            and 0.6 < (r.baseline - run.baseline) / run.size < 1.35
            and abs(r.left - run.left) < run.size
            for r in runs
        )
        ink = [i for i, c in enumerate(run.characters) if c.text.strip()]
        start = len(re.sub(r"\s", "", found[0])) if found and over else 0
        same = "".join(run.characters[i].text for i in ink) == re.sub(r"\s", "", run.text)
        if start and same:
            result += [make(run.characters[: ink[start]]), make(run.characters[ink[start] :])]
        else:
            result.append(run)
    return result


def part_signs(runs: list[Group], ruling: Ruling) -> list[Group]:
    """Parts an unread sign from the text behind it when the line between two cells stands there."""
    result = []
    for run in runs:
        ink = [c for c in run.characters if c.text.strip()]
        parted = [run]
        if len(ink) > 1 and ink[0].drawn and ink[0].text == UNREAD:
            start = run.way.local((ink[0].x, ink[0].y))[0] + ink[0].width  # Its own lines do not count
            end = run.way.local((ink[1].x, ink[1].y))[0]
            low, high = run.baseline, run.baseline + 0.7 * run.size
            if any(start - 0.05 * run.size < at < end and a < low and b > high for at, a, b in ruling.upright):
                parted = [make([ink[0]]), make([c for c in run.characters if c is not ink[0]])]
        result += parted
    return result


def _level(one: Group, two: Group) -> bool:
    alike = 0.7 < one.size / two.size < 1.45
    return alike and abs(one.baseline - two.baseline) < 0.3 * max(one.size, two.size)
