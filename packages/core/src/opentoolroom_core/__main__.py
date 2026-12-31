# SPDX-License-Identifier: Apache-2.0
"""`python -m opentoolroom_core read FILE`: the read command without the AGPL app."""

import argparse
import sys

from .command import add_read, run_read
from .drawing import Check


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m opentoolroom_core")
    add_read(parser.add_subparsers(required=True, metavar="COMMAND"))
    args = parser.parse_args()
    check: Check | None = None
    try:
        from opentoolroom_packs import check_drawing as check
    except ImportError:
        print("opentoolroom-packs is not installed, so limits are not calculated and nothing is checked.")
    return run_read(args, check)


if __name__ == "__main__":
    sys.exit(main())
