# SPDX-License-Identifier: Apache-2.0
"""Engineering rules for each part type."""

from typing import Any

from . import general, sheet_metal, solid_milling

__all__ = ["check_drawing"]


def check_drawing(drawing: dict[str, Any]) -> dict[str, Any]:
    """The rules for every drawing, and then those for the type of part."""
    checked = general.check_drawing(drawing)
    if sheet_metal.is_sheet_metal(checked):
        return sheet_metal.check_drawing(checked)
    return solid_milling.check_drawing(checked)
