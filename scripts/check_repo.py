#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Check that links between files work and that licence files are in place.

Run from anywhere: python scripts/check_repo.py
Uses only the Python standard library.
"""

import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
SKIP = {".git", ".venv", "node_modules", "dist", "build"}

# Folders that must carry their own Apache-2.0 licence file. See LICENSING.md.
APACHE = [
    "packages/core", "packages/service-kit", "packages/cad",
    "packs", "specs", "benchmarks", "examples",
]

MD_LINK = re.compile(r"\]\(([^)\s]+)\)")
HTML_LINK = re.compile(r"""(?:href|src|srcset)=["']([^"'\s]+)["']""")
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)


def files(*suffixes):
    for path in sorted(ROOT.rglob("*")):
        parts = path.relative_to(ROOT).parts
        if path.suffix in suffixes and not SKIP.intersection(parts):
            yield path


def anchors(path):
    """Names that a #link into this file can point to."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        return set(re.findall(r"""\bid=["']([^"']+)["']""", text))
    names = set()
    for heading in re.findall(r"^#{1,6} +(.+?) *$", CODE.sub("", text), re.M):
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        names.add(slug)
    return names


def check_links():
    problems = []
    for path in files(".md", ".html"):
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".md":
            text = CODE.sub("", text)
            links = MD_LINK.findall(text) + HTML_LINK.findall(text)
        else:
            links = HTML_LINK.findall(text)
        for link in links:
            if re.match(r"[a-z][a-z0-9+.-]*:|//", link, re.I):
                continue  # a web address, an email or a data link
            name, _, anchor = link.partition("#")
            target = (path.parent / unquote(name)).resolve() if name else path
            where = path.relative_to(ROOT).as_posix()
            if not target.exists():
                problems.append(f"{where}: no such file: {link}")
            elif anchor and target.suffix in (".md", ".html"):
                if unquote(anchor) not in anchors(target):
                    problems.append(f"{where}: no such heading: {link}")
    return problems


def check_licences():
    problems = []
    for folder in APACHE:
        licence = ROOT / folder / "LICENSE"
        if not licence.is_file():
            problems.append(f"{folder}: LICENSE file is missing")
        elif "Apache License" not in licence.read_text(encoding="utf-8"):
            problems.append(f"{folder}: LICENSE is not Apache-2.0")
    return problems


def main():
    problems = check_links() + check_licences()
    for problem in problems:
        print(problem)
    print(f"{len(problems)} problem(s) found." if problems else "All checks passed.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
