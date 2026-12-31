# SPDX-License-Identifier: Apache-2.0
"""Rules for sheet metal. Thickness, bends and inserts come with 0.0.5."""

import re
from collections.abc import Iterator
from typing import Any

from ..flags import Callout, with_flags

__all__ = ["check_drawing", "is_sheet_metal"]

# Words that only a drawing of a bent or cut sheet prints
SIGNS = re.compile(
    r"\b(?:UP|DOWN)\s*\d+(?:[.,]\d+)?\s*°|\bK-?\s?FACTOR\b|\bFLAT\s+PATTERN\b|\bBEND(?:S|ING)?\s+(?:RADI|LINE|ANGLE)"
    r"|\bSHEET\s?METAL\b|\bUNFOLD",
    re.I,
)


def is_sheet_metal(drawing: dict[str, Any]) -> bool:
    """Whether the sheet itself says so. A flat plate without such words is not recognised."""
    return any(SIGNS.search(text) for text in [*drawing.get("notes", []), *drawing["title_block"].values()])


def check_drawing(drawing: dict[str, Any]) -> dict[str, Any]:
    checked = with_flags(drawing, _doubts)
    checked.setdefault("remarks", []).append(
        "Checked as sheet metal, because of its notes. Thickness, bends and inserts are not read as values yet"
    )
    return checked


def _doubts(callout: Callout) -> Iterator[str]:
    if callout["kind"] in ("diameter", "thread") and "depth" in callout:
        yield "A hole that does not go through is unusual in sheet metal. Check the depth"
