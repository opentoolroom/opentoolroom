# SPDX-License-Identifier: Apache-2.0
"""The typed tables. Each file name says the standard and its edition."""

import csv
from decimal import Decimal
from functools import cache
from importlib.resources import files

Row = dict[str, str]


@cache
def table(name: str) -> tuple[Row, ...]:
    text = (files(__package__) / "tables" / f"{name}.csv").read_text(encoding="utf-8")
    return tuple(csv.DictReader(text.splitlines()))


def row_for(name: str, size: Decimal, **where: str) -> Row | None:
    """The row whose range holds the size: over the first value, up to and including the second."""
    for row in table(name):
        if all(row[k] == v for k, v in where.items()) and Decimal(row["over_mm"]) < size:
            if not row["up_to_mm"] or size <= Decimal(row["up_to_mm"]):
                return row
    return None
