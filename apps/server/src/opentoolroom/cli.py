# SPDX-License-Identifier: AGPL-3.0-only
"""The command line."""

import argparse
import io
import sys
from collections.abc import Sequence
from importlib.metadata import version

from opentoolroom_core.command import add_read, run_read
from opentoolroom_packs import check_drawing


def main(argv: Sequence[str] | None = None) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")  # Some consoles cannot show Ø in a file name
    parser = argparse.ArgumentParser(prog="opentoolroom", description="Turns mechanical drawings into checked data.")
    parser.add_argument("--version", action="version", version=f"opentoolroom {version('opentoolroom')}")
    add_read(parser.add_subparsers(required=True, metavar="COMMAND"))
    return run_read(parser.parse_args(argv), check_drawing)
