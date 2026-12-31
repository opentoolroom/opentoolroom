# SPDX-License-Identifier: Apache-2.0
"""The read command. The app and `python -m opentoolroom_core` share it."""

import argparse
import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .drawing import Check, read_drawing
from .excel import MUST_CHECK, write_excel
from .open_file import CannotRead

PAPER = {
    (210, 297): "A4", (297, 420): "A3", (420, 594): "A2", (594, 841): "A1", (841, 1189): "A0",
    (216, 279): "Letter", (279, 432): "Tabloid", (432, 559): "ANSI C", (559, 864): "ANSI D", (864, 1118): "ANSI E",
}  # fmt: skip
FAILED, NEEDS_A_LOOK = 1, 3  # 2 is used by argparse for a wrong command


def add_read(commands: Any) -> None:
    """Adds `read` to a program."""
    read = commands.add_parser(
        "read",
        help="read a drawing into an Excel sheet and a JSON file",
        description="Reads PDF drawings that a CAD program exported. Works offline and without AI.",
        epilog="Exit codes: 0 all read, 1 a file could not be read or saved, 2 wrong command, "
        "3 something needs a look (only with --strict).",
    )
    read.add_argument("path", type=Path, metavar="FILE", help="a PDF drawing, or a folder with PDF drawings")
    read.add_argument("-o", "--output", type=Path, metavar="FOLDER", help="where to save. Default: beside the drawing")
    read.add_argument("--json-only", action="store_true", help="save no Excel sheet")
    read.add_argument("--overwrite", action="store_true", help="replace results that are already there")
    read.add_argument("--strict", action="store_true", help="return exit code 3 if anything needs a look")


def run_read(args: argparse.Namespace, check: Check | None = None) -> int:
    path: Path = args.path
    if path.is_dir():
        files = sorted(f for f in path.iterdir() if f.suffix.lower() == ".pdf" and f.is_file())
        if not files:
            print(f"There is no PDF file in {path}.")
            return FAILED
    else:
        files = [path]
    failed = look = False
    for file in files:
        try:
            look = _read_one(file, args, check) or look
        except CannotRead as error:
            print(error)
            failed = True
        except OSError as error:
            print(f"{file.name}: the result could not be saved: {error.strerror}.")
            failed = True
    if len(files) > 1 or not failed:
        print(MUST_CHECK)
    return FAILED if failed else NEEDS_A_LOOK if look and args.strict else 0


def _read_one(file: Path, args: argparse.Namespace, check: Check | None) -> bool:
    folder: Path = args.output or file.parent
    targets = [folder / f"{file.stem}{end}" for end in ((".json",) if args.json_only else (".xlsx", ".json"))]
    present = [t.name for t in targets if t.exists()]
    if present and not args.overwrite:
        # Someone may have corrected the sheet by hand
        raise CannotRead(f"{file.name}: {' and '.join(present)} already there. Use --overwrite to replace.")
    drawing = read_drawing(file, check=check).record
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(drawing, ensure_ascii=False, indent=2) + "\n"
    for target in targets:
        if target.suffix == ".json":
            _save(target, lambda part: part.write_bytes(text.encode("utf-8", "replace")))
        else:
            _save(target, lambda part: write_excel(drawing, part))
    return _tell(file, drawing, targets)


def _save(target: Path, write: Callable[[Path], object]) -> None:
    """Writes beside the target first, so that a crash never leaves half a file."""
    number, name = tempfile.mkstemp(prefix=".opentoolroom-", suffix=target.suffix, dir=target.parent)
    os.close(number)
    part = Path(name)
    try:
        write(part)
        part.chmod(0o666 & ~_umask())  # A temporary file is private. The result should be as any other file
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)


def _umask() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return mask


def _tell(file: Path, drawing: dict[str, Any], targets: list[Path]) -> bool:
    pages = drawing["pages"]
    papers = list(dict.fromkeys(_paper(p["width"], p["height"]) for p in pages))
    flagged = sum(bool(c.get("flags")) for c in drawing["callouts"])
    missed = len(drawing["not_read"])
    print(f"{file.name}, {_count(len(pages), 'page')}, {', '.join(papers)}, {drawing['unit']}")
    print(
        f"  {_count(len(drawing['callouts']), 'value')} read, {flagged} {'needs' if flagged == 1 else 'need'} a look, "
        f"{_count(missed, 'place')} not read"
    )
    for remark in drawing["remarks"]:
        print(f"  {remark}")
    if missed and not drawing["callouts"]:
        for reason in dict.fromkeys(p["reason"] for p in drawing["not_read"]):
            print(f"  {reason}")
    print(f"  Saved {' and '.join(t.name for t in targets)}")
    return bool(flagged or missed or drawing["remarks"])


def _paper(width: float, height: float) -> str:
    short, long = sorted((width / 72 * 25.4, height / 72 * 25.4))
    for (a, b), name in PAPER.items():
        if abs(short - a) < 3 and abs(long - b) < 3:
            return name
    return f"{width / 72 * 25.4:.0f} x {height / 72 * 25.4:.0f} mm"


def _count(number: int, name: str) -> str:
    return f"{number} {name}{'' if number == 1 else 's'}"
