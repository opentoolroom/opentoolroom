# SPDX-License-Identifier: AGPL-3.0-only
"""The checks for the repository, the licences and a release."""

import json
import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_licences  # noqa: E402
import check_release  # noqa: E402
import check_repo  # noqa: E402

PLAN = """# 9.9.9 Test

## Decisions

| No. | Question | Answer |
| :-- | :-- | :-- |
| D1 | Which colour? | Blue |

## Steps

- [x] **S1 Build it.**
- [x] **M1 Look at it.** *Pass: fine.* Signed: A person, 2026-12-30

## Release record

| Item | Filled in at release |
| :-- | :-- |
| Version | 9.9.9 |
| After the release: what people said | |
"""


def test_a_finished_plan_passes():
    assert check_release.check_plan(PLAN) == []


@pytest.mark.parametrize(
    ("old", "new", "says"),
    [
        ("- [x] **S1", "- [ ] **S1", "Open box: **S1 Build it.**"),
        ("- [x] **S1", "  * [ ] **S1", "Open box"),
        ("Signed: A person, 2026-12-30", "Signed:", "Not signed"),
        ("| Blue |", "| |", "'D1' has no answer"),
        ("| Version | 9.9.9 |", "| Version | |", "'Version' has no answer"),
        ("## Decisions", "## Other", "no table under 'Decisions'"),
        ("[x]", "x", "no boxes"),
    ],
)
def test_an_unfinished_plan_is_refused(old, new, says):  # S1.2
    assert old in PLAN
    assert says in "\n".join(check_release.check_plan(PLAN.replace(old, new)))


def test_the_command_fails_for_an_open_box_and_names_it(tmp_path, capsys):
    plan = tmp_path / "9.9.9-test.md"
    plan.write_text(PLAN.replace("- [x] **S1", "- [ ] **S1"), encoding="utf-8")
    assert check_release.main([str(plan)]) == 1
    out = capsys.readouterr().out
    assert "Open box: **S1 Build it.**" in out and "9.9.9 is NOT ready" in out


def test_a_file_that_is_no_plan(tmp_path):
    for wrong in ([str(tmp_path / "9.9.9-missing.md")], [str(tmp_path / "notes.md")], [], ["--tag", "0.0.1"]):
        with pytest.raises(SystemExit):
            check_release.main(wrong)


def test_a_tag_checks_the_public_part_only(capsys):
    assert check_release.main(["--tag", "v9.9.9"]) == 1
    out = capsys.readouterr().out
    assert "the version is" in out and "Plan" not in out


def test_text_that_is_only_true_before_the_release(tmp_path, monkeypatch):
    monkeypatch.setattr(check_repo, "ROOT", tmp_path)
    (tmp_path / "README.md").write_text("Fine\nNot on PyPI yet <!-- before-release -->\n", encoding="utf-8")
    assert [p.split(": ")[0] for p in check_release.check_texts(tmp_path)] == ["README.md:2"]


def test_links_with_a_full_address_and_pages_on_pypi(tmp_path, monkeypatch):
    monkeypatch.setattr(check_repo, "ROOT", tmp_path)
    (tmp_path / "packs").mkdir()
    there = "https://github.com/opentoolroom/opentoolroom/blob/main"
    text = f"# A\n[a]({there}/packs/README.md#a) [b]({there}/gone.md) [c](README.md)\n"
    (tmp_path / "packs" / "README.md").write_text(text, encoding="utf-8")
    found = check_repo.check_links()
    assert len(found) == 2
    assert "no such file: gone.md" in found[0] and "needs its full address: README.md" in found[1]


def test_version_changelog_and_results(tmp_path):
    for folder in check_release.PACKAGES:
        (tmp_path / folder).mkdir(parents=True)
        (tmp_path / folder / "pyproject.toml").write_text('[project]\nversion = "1.2.3"\n')
    (tmp_path / "CHANGELOG.md").write_text("## [1.2.3] - 2026-12-30\n")
    results = tmp_path / "benchmarks" / "results" / "1.2.3.json"
    results.parent.mkdir(parents=True)
    results.write_text(json.dumps({"building": {"version": "1.2.3", "hidden": 0}}))
    assert check_release.check_version(tmp_path, "1.2.3") == []
    results.write_text(json.dumps({"building": {"version": "1.2.2", "hidden": 1}}))
    assert len(check_release.check_version(tmp_path, "1.2.3")) == 2
    assert len(check_release.check_version(tmp_path, "1.2.4")) == 5
    app = tmp_path / "apps" / "server" / "pyproject.toml"
    app.write_text('[project]\nversion = "1.2.3"\ndependencies = ["opentoolroom-core==1.2.2", "other==1"]\n')
    assert "it needs opentoolroom-core==1.2.2" in check_release.check_version(tmp_path, "1.2.3")[0]


def test_the_licences_of_what_is_installed():
    assert check_licences.check() == []


@pytest.mark.parametrize(
    ("text", "fine"),
    [
        ("MIT", True),
        ("Apache-2.0 OR GPL-2.0-only", True),
        ("(MIT AND BSD-3-Clause)", True),
        ("MIT AND GPL-3.0-only", False),
        ("AGPL-3.0-only", False),
        ("MIT License, see the file", False),
        ("", False),
    ],
)
def test_which_licences_pass(text, fine):
    assert check_licences.allowed(text) is fine


def test_a_licence_problem_names_the_way_to_the_package():
    ours = {"core": "Apache-2.0", "app": "AGPL-3.0-only"}
    needs = {"core": ["a", "app"], "a": ["b", "gone"], "app": ["core"]}
    licences = {**ours, "a": "MIT", "b": "GPL-3.0-only"}

    def licence(name):
        if name not in licences:
            raise PackageNotFoundError(name)
        return licences[name]

    found = "\n".join(check_licences.check(ours, licence, lambda name: needs.get(name, [])))
    assert "core > a > b: GPL-3.0-only is not on the list" in found
    assert "core > a > gone: not installed" in found
    assert "must not need app" in found


def test_spdx_lines(tmp_path, monkeypatch):
    for folder, line in (("packs", "Apache-2.0"), ("apps", "Apache-2.0"), ("docs", "")):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "a.py").write_text(f"# SPDX-License-Identifier: {line}\n" if line else "x = 1\n")
    monkeypatch.setattr(check_repo, "ROOT", tmp_path)
    assert [p.split(":")[0] for p in check_repo.check_spdx()] == ["apps/a.py", "docs/a.py"]
