# SPDX-License-Identifier: Apache-2.0
"""Characters that follow each other on one line of text."""

from collections.abc import Callable
from dataclasses import dataclass, field

from .cells import Cell
from .characters import DESCENT, UNREAD, Character
from .geometry import Box, Direction, around

HOLE_SIGNS = "Ø⌴⌵↧"  # Often from a second font, and printed larger than the digits


@dataclass(slots=True)
class Group:
    """Characters that belong together, in reading order."""

    text: str
    characters: list[Character]
    angle: float
    size: float
    left: float  # The four sides are measured along the text and upwards, not on the page
    low: float
    right: float
    high: float
    boxed: bool = False
    box_in_doubt: bool = False
    cell: Cell | None = field(default=None, repr=False)

    @property
    def way(self) -> Direction:
        return Direction.of(self.angle)

    @property
    def baseline(self) -> float:
        return self.low - DESCENT * self.size

    @property
    def box(self) -> Box:
        return around(p for c in self.characters for p in c.corners)

    @property
    def unread_sign(self) -> bool:
        return UNREAD in self.text


def join_characters(members: list[Character]) -> list[Group]:
    """Characters that follow each other on one baseline."""
    way = Direction.of(members[0].angle)
    placed = sorted(((*way.local((c.x, c.y)), c) for c in members), key=lambda p: p[0])
    open_runs: list[tuple[list[Character], float, float]] = []  # Characters, end, baseline
    for along, up, c in placed:
        best = None
        for i, (run, end, base) in enumerate(open_runs):
            last = run[-1]
            size = max(last.size, c.size)
            alike = 0.65 if last.text in HOLE_SIGNS or c.text in HOLE_SIGNS else 0.85
            if min(last.size, c.size) < alike * size or abs(up - base) > _step(last, c) * size:
                continue
            gap = (along - end) / size
            wide = 0.75 if last.drawn or c.drawn else 0.45
            if -0.35 < gap < wide and (best is None or gap < best[0]):
                best = gap, i
        if best is None:
            if c.text.strip():
                open_runs.append(([c], along + c.width, up))
        else:
            run, end, base = open_runs[best[1]]
            run.append(c)
            open_runs[best[1]] = run, max(end, along + c.width), base if c.text in "+-±" else up
    return [make(run) for run, _, _ in open_runs]


def _step(last: Character, c: Character) -> float:
    """How much two baselines may differ. CAD programs print + and - a little higher than digits."""
    return 0.25 if last.text in "+-±" or c.text in "+-±" else 0.12


def make(run: list[Character]) -> Group:
    while run and not run[-1].text.strip():
        run = run[:-1]
    way = Direction.of(run[0].angle)
    # A larger sign must not hide how large the text is, or that a second line belongs to the first
    plain = [c for c in run if c.text not in HOLE_SIGNS and c.text.strip()] or run
    size = max(c.size for c in plain)
    text, end = "", None
    for c in run:
        along, _ = way.local((c.x, c.y))
        if end is not None and along - end > 0.18 * size and text[-1:] != " " and c.text != " ":
            text += " "
        text += c.text
        end = along + c.width
    corners = [way.local(p) for c in run for p in c.corners]
    left, _, right, _ = around(corners)
    _, low, _, high = around(way.local(p) for c in plain for p in c.corners)
    return Group(text, list(run), run[0].angle, size, left, low, right, high)


def merge(first: Group, second: Group, text: str) -> Group:
    return Group(
        text,
        first.characters + second.characters,
        first.angle,
        max(first.size, second.size),
        min(first.left, second.left),
        min(first.low, second.low),
        max(first.right, second.right),
        max(first.high, second.high),
        first.boxed or second.boxed,
        first.box_in_doubt or second.box_in_doubt,
        first.cell or second.cell,
    )


def take(runs: list[Group], fits: Callable[[Group], float | None]) -> Group | None:
    """The run with the smallest answer, or nothing."""
    best = min(((d, i) for i, r in enumerate(runs) if (d := fits(r)) is not None), default=None)
    return runs[best[1]] if best else None
