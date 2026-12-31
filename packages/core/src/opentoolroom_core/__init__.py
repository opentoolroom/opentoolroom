# SPDX-License-Identifier: Apache-2.0
"""Reads mechanical drawings from CAD PDFs."""

from .document import read_document
from .drawing import Callout, Drawing, NotRead, read_drawing
from .open_file import CannotRead, Limits, PageGroup, PageText, read_pages

__all__ = [
    "Callout",
    "CannotRead",
    "Drawing",
    "Limits",
    "NotRead",
    "PageGroup",
    "PageText",
    "read_document",
    "read_drawing",
    "read_pages",
]
