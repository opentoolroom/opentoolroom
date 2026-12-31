# SPDX-License-Identifier: Apache-2.0
"""The tolerance for sizes that print none: ISO 2768-1:1989 tables 1 and 2, or the sheet's own note."""

import re
from dataclasses import dataclass, field
from decimal import Decimal

from .tables import row_for

ISO = re.compile(
    r"ISO\s*2768(?:-[12](?=\D|$))?\s*(?::\s*(\d{4}))?\s*(?:[-–(]?\s*(very\s+coarse|coarse|medium|fine|[fmcv])([hkl])?\b)?\s*(?::\s*(\d{4}))?",
    re.I,
)
NUMBER = r"(\d*[.,]?\d+)"
NAME = r"(?<![\w.,])(?:[X0]?[.,](X{1,4})\b|X\b[.,]?)"
PLACES = re.compile(rf"{NAME}\s*[:=]?\s*±\s*{NUMBER}", re.I)
ANGLE_PLACES = re.compile(rf"{NAME}\s*°\s*[:=]?\s*±\s*{NUMBER}\s*°?", re.I)
# A rule for some holes only, up to the next rule
HOLES = re.compile(rf"[^;]*\b(?:SCREW\s+HOLES?|COUNTERBORES?)\b[^;±]*±\s*{NUMBER}[^;]*", re.I)
WORDS = re.compile(rf"\b(ONE|TWO|THREE|FOUR)\s+PLACES?\s+DECIMALS?\s*[:=]?\s*±\s*{NUMBER}", re.I)
COUNT = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4}
ANGULAR = re.compile(r"\bANG(?:LES?|ULAR)\b.*?(?=;|\bLINEAR\b|$)", re.I)
DEGREES = re.compile(rf"±\s*{NUMBER}\s*(?:°|DEG\b)", re.I)
LINEAR = re.compile(rf"±\s*{NUMBER}(?![\d.,]*\s*°|[.,]?\d)")


@dataclass(frozen=True)
class GeneralTolerance:
    """What the sheet says about sizes without a tolerance."""

    source: str
    iso_class: str = ""  # f, m, c or v
    edition: str = ""  # As printed. Empty when no year stands there
    single: Decimal | None = None
    angle: Decimal | None = None  # Degrees
    by_places: dict[int, Decimal] = field(default_factory=dict)
    angle_by_places: dict[int, Decimal] = field(default_factory=dict)
    holes: Decimal | None = None  # What the sheet says about screw holes and counterbores only
    problem: str = ""  # Why no limits can be calculated

    def for_length(self, size: Decimal, places: int, edge: bool) -> Decimal | None:
        if self.iso_class:
            if size < Decimal("0.5"):
                return None  # Both tables start at 0.5 mm
            inside = max(size, Decimal("0.51"))  # The first range starts at 0.5 itself, not over it
            where = {"table": "edge" if edge else "linear", "class": self.iso_class}
            row = row_for("iso2768-1_1989", inside, **where)
            return Decimal(row["plus_minus"]) if row else None
        return self.by_places.get(places, self.single)

    def for_angle(self, places: int) -> Decimal | None:
        return self.angle_by_places.get(places, self.angle)


def read_general_tolerance(text: str) -> GeneralTolerance | None:
    """From the title block field. None when the sheet names no general tolerance."""
    iso = [m for m in ISO.finditer(text)]
    text = text.replace("+/-", "±")
    own = "±" in text
    if iso and own:
        return GeneralTolerance(text, problem="The sheet names ISO 2768 and its own tolerance. Which one applies?")
    if iso:
        classes = {m[2][0].lower() for m in iso if m[2]}
        years = {y for m in iso for y in (m[1], m[4]) if y}
        if len(classes) != 1 or len(years) > 1:
            return GeneralTolerance(text, problem="ISO 2768 is named, but not one single class")
        edition = years.pop() if years else ""
        if edition not in ("", "1989"):
            return GeneralTolerance(text, problem=f"The tables of ISO 2768:{edition} are not in this program yet")
        iso_class = classes.pop()
        return GeneralTolerance(f"ISO 2768-{iso_class}, 1989", iso_class, edition)
    if own:
        degrees = {_decimal(d[1]) for m in ANGULAR.finditer(text) for d in DEGREES.finditer(m[0])}
        text_ = ANGULAR.sub("", text)
        holes = {_decimal(m[1]) for m in HOLES.finditer(text_)}
        text_ = HOLES.sub("", text_)
        turns = {len(m[1] or ""): _decimal(m[2]) for m in ANGLE_PLACES.finditer(text_)}
        text_ = ANGLE_PLACES.sub("", text_)
        found = [(len(m[1] or ""), _decimal(m[2])) for m in PLACES.finditer(text_)]
        found += [(COUNT[m[1].upper()], _decimal(m[2])) for m in WORDS.finditer(text_)]
        places = dict(found)
        rest = [_decimal(m[1]) for m in LINEAR.finditer(WORDS.sub("", PLACES.sub("", text_)))]
        if len(set(found)) > len(places):
            return GeneralTolerance(text, problem="The note gives two values for the same number of decimals")
        if len(rest) > 1:
            return GeneralTolerance(text, problem="The note holds several values and is not understood")
        angle = degrees.pop() if len(degrees) == 1 else None  # Two values are for machining and bending
        if places or rest or angle or turns:
            return GeneralTolerance(
                "Note on the sheet",
                single=rest[0] if rest else None,
                angle=angle,
                by_places=places,
                angle_by_places=turns,
                holes=holes.pop() if len(holes) == 1 else None,
            )
    return None


def _decimal(text: str) -> Decimal:
    return Decimal(text.replace(",", "."))
