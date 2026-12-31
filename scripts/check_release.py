#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Refuse a release that is not finished.

    uv run python scripts/check_release.py PATH/0.0.1-reader.md

Runs on the maintainer's computer, because the plan is private. The version comes
from the name of the plan. Nothing is changed, and nothing is published.

GitHub runs the public part with --tag v0.0.1 instead of a plan.
"""

import argparse
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import check_licences
import check_repo

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = ["packages/core", "packs", "apps/server"]
# Stands in a comment beside text that is only true until the release
NOT_YET = "before-release"


def section(text: str, title: str) -> str:
    found = re.search(rf"^## {re.escape(title)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return found[1] if found else ""


def rows(text: str) -> list[list[str]]:
    """The rows of a table without its head."""
    lines = [line.strip() for line in text.splitlines() if line.strip().startswith("|")]
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in lines[2:]]


def check_plan(text: str) -> list[str]:
    problems = []
    boxes = re.findall(r"^\s*[-*+] \[(.)\] (.*)$", text, re.M)
    if not boxes:
        problems.append("The plan has no boxes. Is it the right file?")
    problems += [f"Open box: {what[:90]}" for mark, what in boxes if mark not in "xX"]
    problems += [
        f"Not signed: {what[:60]}" for _, what in boxes if re.search(r"Signed:\s*$", what)
    ]  # A tick alone is no signature
    for title in ("Decisions", "Release record"):
        found = rows(section(text, title))
        if not found:
            problems.append(f"The plan has no table under '{title}'")
        for row in found:
            if not row[-1] and not row[0].startswith("After the release"):
                problems.append(f"{title}: '{row[0]}' has no answer")
    return problems


def check_version(root: Path, version: str) -> list[str]:
    problems = []
    for folder in PACKAGES:
        name = f"{folder}/pyproject.toml"
        project = tomllib.loads((root / name).read_text(encoding="utf-8"))["project"]
        if project["version"] != version:
            problems.append(f"{name}: the version is {project['version']}, not {version}")
        for needed in project.get("dependencies", []):
            if needed.startswith("opentoolroom") and not needed.endswith(f"=={version}"):
                problems.append(f"{name}: it needs {needed}, not version {version}")
    if not re.search(
        rf"^## \[{re.escape(version)}\] - \d{{4}}-\d\d-\d\d$", (root / "CHANGELOG.md").read_text(encoding="utf-8"), re.M
    ):
        problems.append(f"CHANGELOG.md: there is no part '## [{version}] - DATE'")
    results = root / "benchmarks" / "results" / f"{version}.json"
    if not results.is_file():
        problems.append(f"benchmarks/results/{version}.json is missing. score.py --save writes it")
    else:
        for name, one in json.loads(results.read_text(encoding="utf-8")).items():
            if one["version"] != version:
                problems.append(f"The results of '{name}' come from version {one['version']}. Run the benchmark again")
            if one["hidden"]:
                problems.append(f"The results of '{name}' hold {one['hidden']} mistake(s) that nothing warns about")
    return problems


def check_texts(root: Path) -> list[str]:
    """Finds what must be changed on the day of the release, such as "not on PyPI yet"."""
    problems = []
    for path in check_repo.files(".md", ".html"):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if f"<!-- {NOT_YET}" in line:
                problems.append(
                    f"{path.relative_to(root).as_posix()}:{number}: this text is only true before the release"
                )
    return problems


def check_git(root: Path) -> list[str]:
    done = subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True, check=False)
    if done.returncode:
        return ["Git cannot tell whether everything is committed"]
    count = len(done.stdout.splitlines())
    return [f"{count} file(s) are changed and not committed"] if count else []


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    p.add_argument("plan", type=Path, nargs="?", help="the plan of the release, such as 0.0.1-reader.md")
    p.add_argument("--tag", help="check only what is public, for this tag, such as v0.0.1")
    args = p.parse_args(argv)
    if (args.plan is None) == (args.tag is None):
        p.error("name a plan, or use --tag")
    number = r"\d+(?:\.\d+){2,3}"
    version = re.fullmatch(f"v({number})", args.tag) if args.tag else re.match(f"({number})[-.]", args.plan.name)
    if not version or (args.plan and not args.plan.is_file()):
        p.error("a plan is a file such as 0.0.1-reader.md, and a tag looks like v0.0.1")
    parts = {"Plan": check_plan(args.plan.read_text(encoding="utf-8"))} if args.plan else {}
    parts |= {
        "Version": check_version(ROOT, version[1]),
        "Texts": check_texts(ROOT),
        "Git": check_git(ROOT),
        "Repository": check_repo.check(),
        "Licences": check_licences.check(),
    }
    for name, problems in parts.items():
        print(f"{name}: {'ok' if not problems else ''}")
        for problem in problems:
            print(f"  {problem}")
    count = sum(map(len, parts.values()))
    print(f"\n{version[1]} is {f'NOT ready. {count} thing(s) are open' if count else 'ready'}.")
    if not count and args.plan:
        print("This does not run the tests or the benchmark. GitHub runs the tests again when you tag.")
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main())
