# SPDX-License-Identifier: Apache-2.0
"""Rules for every mechanical drawing: fits, general tolerances, threads and datums."""

from .check import check_drawing

__all__ = ["check_drawing"]
