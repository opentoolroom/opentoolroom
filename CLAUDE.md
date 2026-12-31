# OpenToolroom

A free, open-source app that reads mechanical drawings and turns them into checked data. Inspection sheets come first, then quotes. Read `README.md`, `ROADMAP.md` and `docs/architecture.md` before larger changes.

## Rules for the code

- AI may copy what is printed. Code does every calculation. An engineer approves.
- Never guess. A place that could not be read goes into `not_read`. A doubtful value gets a flag.
- Numbers stay text exactly as printed. 25.0 is not 25, and a decimal comma stays a comma.
- Positions are in points from the top left of the page, after rotation.
- A boxed or bracketed size never takes the general tolerance.
- The data format is `specs/drawing-doc.schema.json`. Do not change it without asking.
- Python 3.12 or newer, `pypdfium2` for PDF text. PyMuPDF and Ultralytics YOLO are allowed only for comparing results, as described in `docs/technology.md`. Never import them in the app, core or packs. Ask before adding any dependency.
- Build only what the current release in `ROADMAP.md` needs.

## Commands

```bash
python3 -m venv .venv && .venv/bin/pip install -r benchmarks/requirements.txt
.venv/bin/python -m unittest discover benchmarks/tests
python3 scripts/check_repo.py
uv sync && uv run ruff check . && uv run mypy && uv run pytest
.venv/bin/python benchmarks/score.py ANSWERS READER_OUTPUT --mistakes
```

Run the tests and `check_repo.py` before every commit. Never change an expected answer to make a score better. If a reader and an answer disagree, look at the drawing.

## Where things are

- `benchmarks/score.py`: scores a reader against the right answers
- `benchmarks/pdf_text.py`: tests how much of the answers is held as PDF text
- `benchmarks/check_page.py` and `check_page.html`: page for checking answers by eye
- `benchmarks/practice/`: public practice drawings and answers. `make_practice.py` draws EX-02 to EX-07. Change the script, never the files
- Tests are in the `tests` folder of each package, of `benchmarks` and of `scripts`
- `scripts/check_repo.py`: checks links, licence files and SPDX lines. `check_licences.py`: licences of dependencies. `check_release.py PLAN`: refuses an unfinished release
- Text that is only true before a release gets an HTML comment with the word `before-release`. `check_release.py` lists it
- `specs/`: data format. `docs/`: website (`index.html`, `assets/`) and design documents
- `benchmarks/run_reader.py`: runs the reader on a folder. For unseen drawings use only `--totals`, and never open them
- `benchmarks/answer-guide.md`: how to write right answers. Follow it for every answer file
- `benchmarks/pick_drawings.py`: lists drawings of a collection that were never used, without opening them
- `benchmarks/grouping.py`: how many callouts are grouped as in the answers
- `packages/core/src/opentoolroom_core/`: the reader. `packs/`: engineering checks, `general` for every part, then `sheet_metal` or `solid_milling`. `apps/server/`: the `opentoolroom` command
- `packages/` (others), `services/`, `apps/web/`: only README files so far

Do not read `assets/*.svg` or `LICENSE` files unless the task is about them. They are large.

## This repository is public

- No customer or employer drawings, ever. Add a drawing only when its licence allows it.
- No passwords, keys, private plans or personal email addresses.
- Licences differ by folder. See `LICENSING.md`.
- Sign commits in Apache-2.0 folders with `git commit -s`. Do not push without being asked.
- Write documents in plain, short English.
