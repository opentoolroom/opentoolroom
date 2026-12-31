# SPDX-License-Identifier: Apache-2.0
"""One call for use from Python: read_drawing("bracket.pdf")."""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .document import read_document
from .open_file import Limits

Record = dict[str, Any]
Check = Callable[[Record], Record]


@dataclass(frozen=True, slots=True, kw_only=True)
class Callout:
    """One callout. The names are those of specs/drawing-doc.schema.json, and None means not printed."""

    id: str
    page: int
    box: tuple[float, ...] | None
    text: str
    kind: str
    count: int | None = None
    size: str | None = None
    limits: dict[str, str] | None = None
    upper: str | None = None
    lower: str | None = None
    fit: str | None = None
    angle: str | None = None
    pitch: str | None = None
    drill: str | None = None
    depth: str | None = None
    depth_minimum: bool = False
    depth_upper: str | None = None
    depth_lower: str | None = None
    through: bool = False
    counterbore: dict[str, str] | None = None
    countersink: dict[str, str] | None = None
    mark: str | None = None
    ordinate: bool = False
    typical: bool = False
    characteristic: str | None = None
    diameter_zone: bool = False
    datums: list[str] = field(default_factory=list)
    modifiers: list[dict[str, str]] = field(default_factory=list)
    lay: str | None = None
    read_by: str | None = None
    checks: dict[str, str] | None = None
    confidence: float | None = None
    flags: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class NotRead:
    """A place where something is printed that could not be read."""

    page: int
    box: tuple[float, ...]
    reason: str


@dataclass(frozen=True, slots=True)
class Drawing:
    unit: str
    title_block: dict[str, str]
    notes: list[str]
    datums: list[str]
    remarks: list[str]
    callouts: list[Callout]
    not_read: list[NotRead]
    record: Record = field(repr=False)  # Everything, as it is saved in the JSON file


def read_drawing(path: str | Path, *, check: Check | None = None, limits: Limits | None = None) -> Drawing:
    """Reads a PDF that a CAD program exported. Raises CannotRead with a reason that a person understands.

    `check` adds engineering checks, such as `check_drawing` from opentoolroom_packs.
    """
    record = read_document(path, limits)
    if check:
        record = check(record)
    return Drawing(
        unit=record["unit"],
        title_block=record["title_block"],
        notes=record["notes"],
        datums=record["datums"],
        remarks=record["remarks"],
        callouts=[Callout(**{**c, "box": c["box"] and tuple(c["box"])}) for c in record["callouts"]],
        not_read=[NotRead(p["page"], tuple(p["box"]), p["reason"]) for p in record["not_read"]],
        record=record,
    )
