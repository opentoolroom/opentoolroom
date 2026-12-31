# SPDX-License-Identifier: Apache-2.0
"""Shared by the packs."""

import copy
from collections.abc import Callable, Iterator
from decimal import Decimal
from typing import Any

Callout = dict[str, Any]


def with_flags(drawing: dict[str, Any], doubts: Callable[[Callout], Iterator[str]]) -> dict[str, Any]:
    """A copy of the drawing with a flag for each doubt."""
    drawing = copy.deepcopy(drawing)
    for callout in drawing["callouts"]:
        if new := list(doubts(callout)):
            callout["flags"] = [*callout.get("flags", []), *new]
    return drawing


def number(text: str) -> Decimal:
    return Decimal(text.replace(",", "."))
