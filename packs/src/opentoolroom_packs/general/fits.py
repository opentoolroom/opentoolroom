# SPDX-License-Identifier: Apache-2.0
"""Limits of a fit such as H7 or g6, from ISO 286-1:1988, tables 1 to 3, for sizes up to 500 mm.

ISO 286-1:2010 gives the same numbers for all fits here. The notes below name the tables of 1988.
"""

import re
from decimal import Decimal

from .tables import row_for

MICRON = Decimal("0.001")
SHAFTS = "iso286-1_1988_shafts"
HOLES = "iso286-1_1988_holes"


def fit_limits(size: Decimal, fit: str) -> tuple[Decimal, Decimal] | None:
    """Lower and upper deviation in mm, or None when the tables here do not hold this fit."""
    found = re.fullmatch(r"([A-Za-z]{1,2})(\d{1,2})", fit)
    grades = row_for("iso286-1_1988_grades", size)
    if not found or grades is None or f"IT{int(found[2])}" not in grades:
        return None
    letter, grade = found[1], int(found[2])
    width = int(grades[f"IT{grade}"])
    if letter in ("js", "JS"):  # Half on each side
        half = Decimal(width) / 2 * MICRON
        return -half, half
    if letter.islower():
        limits = _shaft(size, letter, grade, width)
    elif letter.isupper():
        limits = _hole(size, letter, grade, width)
    else:
        return None
    return (limits[0] * MICRON, limits[1] * MICRON) if limits else None


def _shaft(size: Decimal, letter: str, grade: int, width: int) -> tuple[int, int] | None:
    row = row_for(SHAFTS, size)
    if row is None or letter in "ab" and size <= 1:  # Table 2, note 1
        return None
    if letter == "j":
        name = {5: "j5_j6", 6: "j5_j6", 7: "j7"}.get(grade, "")
    elif letter == "k":
        name = "k4_to_k7"
    else:
        name = letter
    if not row.get(name):
        return None
    start = 0 if letter == "k" and grade > 7 else int(row[name])
    return (start - width, start) if letter in "abcdefgh" else (start, start + width)


def _hole(size: Decimal, letter: str, grade: int, width: int) -> tuple[int, int] | None:
    shafts, holes = row_for(SHAFTS, size), row_for(HOLES, size)
    if shafts is None or holes is None or letter in "AB" and size <= 1:  # Table 3, note 1
        return None
    if letter in "ABCDEFGH":  # The mirror of the shaft
        start = -int(shafts[letter.lower()])
        return start, start + width
    delta = int(holes[f"delta_IT{grade}"]) if grade <= 8 else 0
    if letter == "J":
        if f"J{grade}" not in holes:
            return None
        top = int(holes[f"J{grade}"])
    elif letter == "K":
        if grade > 8 and size > 3:  # Table 3 is empty here
            return None
        top = int(holes["K_base"]) + delta
    elif letter == "M":
        top = -9 if grade == 6 and 250 < size <= 315 else int(holes["M_base"]) + delta  # Note 4
    elif letter == "N":
        if grade > 8 and size <= 1:  # Note 5
            return None
        top = int(holes["N_above_IT8"]) if grade > 8 else int(holes["N_base"]) + delta
    elif letter in "PRSTU" and shafts[letter.lower()]:
        top = -int(shafts[letter.lower()]) + (delta if grade <= 7 else 0)
    else:
        return None
    return top - width, top
