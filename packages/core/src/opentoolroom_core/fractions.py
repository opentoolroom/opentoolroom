# SPDX-License-Identifier: Apache-2.0
"""Fractions that are printed as two small numbers over each other, with a line between them.

Their digits must stay together. Read one by one, 2 3/4 becomes the sizes 3 and 4.
"""

import re

from .cells import Ruling
from .characters import UNREAD, Character
from .geometry import Direction
from .runs import Group, join_characters, merge

PARTS = (2, 4, 8, 16, 32, 64, 128)
SLASH = "\u2044"  # The slash of a fraction, so that nothing takes 15⁄16 for two limits


def join_fractions(runs: list[Group], ruling: Ruling) -> list[Group]:
    whole = [r for r in runs if re.fullmatch(r"\s*\d{1,3}\s*", r.text)]
    used: set[int] = set()
    found = []
    bars = []
    for over in whole:
        for under in whole:
            if over is under or {id(over), id(under)} & used or not (bar := _bar(over, under, ruling)):
                continue
            bars.append(bar)
            fraction = merge(over, under, f"{over.text.strip()}{SLASH}{under.text.strip()}")
            used |= {id(over), id(under)}
            found.append((fraction, bar[0]))
    rest = _without_bars([r for r in runs if id(r) not in used], bars)
    for fraction, level in found:
        size = fraction.size
        # The bar stands at half the height of the text beside it, whatever line that text is on
        beside = [r for r in rest if 0.15 < (level - r.baseline) / r.size < 0.65 and 0.8 < r.size / size < 1.6]
        before = [r for r in beside if -0.3 < (fraction.left - r.right) / size < 0.5]
        behind = [r for r in beside if -0.3 < (r.left - fraction.right) / size < 0.9]
        if before:
            first = max(before, key=lambda r: r.right)
            gap = "" if first.text.strip().endswith("Ø") else " "
            fraction = merge(first, fraction, f"{first.text.strip()}{gap}{fraction.text}")
            rest = [r for r in rest if r is not first]
        if behind:
            last = min(behind, key=lambda r: r.left)
            fraction = merge(fraction, last, f"{fraction.text} {last.text.strip()}")
            rest = [r for r in rest if r is not last]
        rest.append(fraction)
    return rest


def _without_bars(runs: list[Group], bars: list[tuple[float, float, float]]) -> list[Group]:
    """The bar of a fraction beside other text also looks like a drawn minus. Here it is known to be none."""

    def is_bar(c: Character) -> bool:
        along, _ = Direction.of(c.angle).local((c.x, c.y))
        signs = c.drawn and c.text == UNREAD
        return signs and any(abs(along - a) < 0.5 and abs(along + c.width - b) < 0.5 for _, a, b in bars)

    result = []
    for run in runs:
        left = [c for c in run.characters if not is_bar(c)]
        result += [run] if len(left) == len(run.characters) else join_characters(left) if left else []
    return result


def _bar(over: Group, under: Group, ruling: Ruling) -> tuple[float, float, float] | None:
    """The short line between two numbers. A dimension line between two sizes is much longer."""
    size = max(over.size, under.size)
    rise = (over.baseline - under.baseline) / size
    middle = (over.left + over.right) / 2
    top, bottom = int(over.text), int(under.text)
    # Parts of an inch only: 15/16 is one, 170 over 175 are two sizes
    if bottom not in PARTS or top >= bottom or top % 2 == 0:
        return None
    if min(over.size, under.size) < 0.9 * size or not 0.7 < rise < 1.4:
        return None
    if abs(middle - (under.left + under.right) / 2) > 0.3 * size:
        return None
    wide = max(over.right - over.left, under.right - under.left)
    lines = (
        (at, first, last)
        for at, first, last in ruling.flat
        if under.baseline + 0.5 * size < at < over.baseline + 0.1 * size
        and first < middle < last
        and 0.6 * wide < last - first < wide + 0.8 * size
    )
    return next(lines, None)
