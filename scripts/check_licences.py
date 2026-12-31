#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Check the licence of every package that gets installed with OpenToolroom.

    uv run python scripts/check_licences.py

AGPL and GPL packages must not enter the Apache-2.0 folders. Only licences on the
list below pass. Anything else needs a person who reads its licence first.
Tools for development are not looked at, because users do not get them.
"""

import re
import sys
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, metadata, requires

OURS = {"opentoolroom-core": "Apache-2.0", "opentoolroom-packs": "Apache-2.0", "opentoolroom": "AGPL-3.0-only"}
ALLOWED = {"MIT", "MIT-CMU", "BSD", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "ISC", "PSF-2.0", "0BSD"}
# Packages that do not name their licence in the usual way. A person read it: name, exact text, meaning
READ_BY_HAND = {
    # The wheel also holds PDFium and the libraries inside it, all under permissive licences
    "pypdfium2": ("BSD-3-Clause, Apache-2.0, dependency licenses", "BSD-3-Clause AND Apache-2.0"),
}
Licence = Callable[[str], str]
Needs = Callable[[str], list[str]]


def plain(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def licence_of(name: str) -> str:
    about = metadata(name)
    text: str = about.get("License-Expression") or about.get("License") or ""
    known = READ_BY_HAND.get(plain(name))
    return known[1] if known and known[0] == text else text.strip()


def needs_of(name: str) -> list[str]:
    """The packages that this one installs, without its extras. One that is only for another system is reported too."""
    found = []
    for line in requires(name) or []:
        needed, _, marker = line.partition(";")
        if "extra" not in marker:
            found.append(plain(re.split(r"[\s<>=!~\[(@]", needed.strip())[0]))
    return found


def allowed(text: str) -> bool:
    """True when every part joined by AND is allowed, and at least one of those joined by OR."""
    if not text or len(text) > 200:
        return False
    either = re.split(r"\s+OR\s+", text.replace("(", "").replace(")", ""))
    return any(all(part.strip() in ALLOWED for part in re.split(r"\s+AND\s+", one)) for one in either)


def check(ours: dict[str, str] = OURS, licence: Licence = licence_of, needs: Needs = needs_of) -> list[str]:
    problems = []
    for package, expected in ours.items():
        if licence(package) != expected:
            problems.append(f"{package}: says {licence(package) or 'no licence'}, and should say {expected}")
        ways = {package: package}
        for name in ways_through(package, ways, needs):
            if name in ours:
                if expected == "Apache-2.0" and ours[name] != expected:
                    problems.append(f"{ways[name]}: an Apache-2.0 package must not need {name} ({ours[name]})")
                continue
            try:
                text = licence(name)
            except PackageNotFoundError:
                problems.append(f"{ways[name]}: not installed here, so its licence is not known")
                continue
            if not allowed(text):
                problems.append(f"{ways[name]}: {' '.join(text.split())[:80] or 'names no licence'} is not on the list")
    return problems


def ways_through(package: str, ways: dict[str, str], needs: Needs) -> list[str]:
    """Everything that a package needs, also through others. `ways` keeps how each one was reached."""
    names = [package]
    for name in names:  # Grows while it is read
        try:
            needed = needs(name)
        except PackageNotFoundError:
            continue
        for other in needed:
            if other not in ways:
                ways[other] = f"{ways[name]} > {other}"
                names.append(other)
    return names[1:]


def main() -> int:
    problems = check()
    for problem in problems:
        print(problem)
    print(f"{len(problems)} problem(s) found." if problems else "All licences are fine.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
