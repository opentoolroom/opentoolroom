# SPDX-License-Identifier: Apache-2.0
"""Opens a PDF in a separate process with limits.

A file from outside can be damaged or built to do harm. The child process reads
it, and this process only takes JSON from the child and stops it at a limit.
"""

import json
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .geometry import Box
from .memory import used_memory

MB = 1024 * 1024
LARGEST_OUTPUT = 64 * MB  # For one page. A real drawing needs far less than 1 MB


@dataclass(frozen=True, slots=True)
class Limits:
    file_mb: int = 50
    pages: int = 20
    seconds_per_page: float = 30
    memory_mb: int = 1024
    page_side: float = 14400  # Points, 5 m. The largest side that the PDF format allows by default


class CannotRead(Exception):
    """The file cannot be read. The text says why, in words for the user."""


@dataclass(frozen=True, slots=True)
class PageGroup:
    text: str
    box: Box
    angle: float
    size: float
    boxed: bool


@dataclass(frozen=True, slots=True)
class PageText:
    """What was read on one page. `problem` says why a page has none."""

    page: int
    width: float
    height: float
    groups: list[PageGroup]
    problem: str | None = None
    callouts: list[dict[str, Any]] = field(default_factory=list)
    not_read: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    datums: list[str] = field(default_factory=list)
    title_block: dict[str, str] = field(default_factory=dict)
    left_out: list[dict[str, str]] = field(default_factory=list)


def read_pages(path: str | Path, limits: Limits | None = None) -> list[PageText]:
    """Every page of a drawing, or CannotRead."""
    limits = limits or Limits()
    path = Path(path)
    try:
        size = path.stat().st_size
        if not path.is_file():
            raise CannotRead(f"{path.name} is not a file.")
        with path.open("rb") as file:
            start = file.read(1024)
    except OSError as error:
        raise CannotRead(f"{path.name} cannot be opened: {error.strerror}.") from None
    if size > limits.file_mb * MB:
        raise CannotRead(f"{path.name} is {size / MB:.0f} MB. The limit is {limits.file_mb} MB.")
    if b"%PDF-" not in start:
        raise CannotRead(f"{path.name} is not a PDF file.")
    return [_page(message) for message in _messages(path, limits)]


def _page(message: dict[str, Any]) -> PageText:
    groups = [PageGroup(**{**g, "box": tuple(g["box"])}) for g in message["groups"]]
    return PageText(**{**message, "groups": groups})


def _messages(path: Path, limits: Limits) -> Iterator[dict[str, Any]]:
    settings = json.dumps(asdict(limits))
    child = subprocess.Popen(
        [sys.executable, "-I", "-m", "opentoolroom_core.reader_process", str(path.resolve()), settings],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    stopped: list[str] = []
    deadline = [time.monotonic() + limits.seconds_per_page + 5]  # Starting Python takes a moment too
    finished = threading.Event()

    def watch() -> None:
        while not finished.wait(0.05):
            if time.monotonic() > deadline[0]:
                stopped.append(f"A page took longer than {limits.seconds_per_page:g} seconds.")
            elif used_memory(child.pid) > limits.memory_mb * MB:
                stopped.append(f"The file needs more than {limits.memory_mb} MB of memory.")
            if stopped:
                child.kill()
                return

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    complete = False
    try:
        assert child.stdout is not None
        while line := child.stdout.readline(LARGEST_OUTPUT):
            deadline[0] = time.monotonic() + limits.seconds_per_page
            try:
                message = json.loads(line)
            except ValueError:
                break  # Cut off, because the child was stopped or wrote too much
            if "error" in message:
                raise CannotRead(f"{path.name}: {message['error']}")
            if "done" in message:
                complete = True
                break
            yield message
    finally:
        finished.set()
        watcher.join()
        child.kill()
        child.wait()
        if child.stdout:
            child.stdout.close()
    if stopped:
        raise CannotRead(f"{path.name}: {stopped[0]} Reading was stopped.")
    if not complete:
        raise CannotRead(f"{path.name} is damaged, or uses too much memory. Reading stopped before the end.")
