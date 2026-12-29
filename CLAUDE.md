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
.venv/bin/python benchmarks/score.py ANSWERS READER_OUTPUT --mistakes
```

Run the tests and `check_repo.py` before every commit. Never change an expected answer to make a score better. If a reader and an answer disagree, look at the drawing.

## Where things are

- `benchmarks/score.py`: scores a reader against the right answers
- `benchmarks/pdf_text.py`: tests how much of the answers is held as PDF text
- `benchmarks/check_page.py` and `check_page.html`: page for checking answers by eye
- `benchmarks/tests/`: all tests. `benchmarks/practice/`: public sample drawing and answer
- `scripts/check_repo.py`: checks links and licence files
- `specs/`: data format. `docs/`: website (`index.html`, `assets/`) and design documents
- `packages/`, `services/`, `apps/`, `packs/`: only README files so far

Do not read `assets/*.svg` or `LICENSE` files unless the task is about them. They are large.

## This repository is public

- No customer or employer drawings, ever. Add a drawing only when its licence allows it.
- No passwords, keys, private plans or personal email addresses.
- Licences differ by folder. See `LICENSING.md`.
- Sign commits in Apache-2.0 folders with `git commit -s`. Do not push without being asked.
- Write documents in plain, short English.
