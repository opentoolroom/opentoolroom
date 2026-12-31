# Benchmarks

A fixed set of test drawings with the right answers, and a script that scores a reader against them.

> **Status:** the scoring script, the checking page and seven practice drawings are here. The public test set arrives with [0.0.2](../ROADMAP.md). The totals of each release are in [`results`](results).

## Use it

```bash
pip install -r benchmarks/requirements.txt

# Compare a reader's files with the right answers
python benchmarks/score.py benchmarks/practice my-output/ --mistakes

# The same, and add the totals to a results file. It holds counts only
python benchmarks/score.py ANSWERS my-output/ --save benchmarks/results/0.0.1.json --name building

# See how much of the answers the PDF files hold as text
python benchmarks/pdf_text.py benchmarks/practice benchmarks/practice --missing

# Run the reader on a folder, then score it (needs `uv sync`)
uv run python benchmarks/run_reader.py DRAWINGS my-output/ --answers ANSWERS
uv run python benchmarks/score.py ANSWERS my-output/ --mistakes

# Only counts, for drawings that nobody should see before their answers exist
uv run python benchmarks/run_reader.py DRAWINGS --totals

# See how many callouts are grouped as in the answers (needs `uv sync`)
uv run python benchmarks/grouping.py ANSWERS DRAWINGS --mistakes --pictures my-pictures/

# Draw the practice sheets EX-02 to EX-07 again (needs `uv sync`)
uv run python benchmarks/make_practice.py

# Make a page where a person checks the answers against the drawings
python benchmarks/check_page.py benchmarks/practice benchmarks/practice
```

The checking page is one HTML file that works offline. It shows each value beside its place on the drawing and marks in orange what code could not confirm. Correct what is wrong, add what is missing, then press **Save my answers**. The saved file works with both scripts above. The page holds pictures of the drawings, so it is saved in `private`, which Git ignores.

Write answers as described in the [answer guide](answer-guide.md). Answers and reader output use the same format, [`DrawingDoc`](../specs/drawing-doc.schema.json). An answer file says `draft` until a person has compared it with the drawing, and `confirmed` after that.

The score keeps six kinds of mistake apart, because they cost a shop different amounts:

| Mistake | Meaning |
| :-- | :-- |
| Wrong, flagged | The value is wrong, and the reader asked for a check |
| Wrong, not flagged | The value is wrong, and nothing says so. The worst one |
| Missed, shown | The reader says that it could not read this place |
| Missed, hidden | The size is missing, and nothing says so |
| Invented, flagged | The value is not on the drawing, and the reader asked for a check |
| Invented, not flagged | The value is not on the drawing, and nothing says so |

## Results of 0.0.1

[`results/0.0.1.json`](results/0.0.1.json) holds the totals of the released version. The reader was improved with all of these drawings, so **none of these numbers is a blind score**.

| Set | Drawings | Sizes right |
| :-- | --: | --: |
| Building | 20 | 647 of 647 |
| Unseen, first set, run again | 10 | 203 of 205 |
| Last blind test, run again | 20 | 305 of 308 |
| Practice | 7 | 49 of 54 |

The blind score is the first run on the third set, before anything was changed: 304 of 308 (98.7%). The answers of the 10 drawings in the second set are drafts that no person has confirmed. In all four sets, every size that is not right is flagged or listed as not read. Only the practice drawings are public.

## Limits

The first checkpoint needs 90% of sizes right, and none of the three mistakes that nothing warns about. A reader that flags everything, or marks the whole page as not read, helps nobody. So the score also compares three numbers with a limit: right values that carry a flag (20%), page area not read (5% on average) and time for one page (10 s).

- **Title block:** scored field by field, apart from the sizes. It has no flags in the format, so a wrong or missing field is not marked.
- **Range:** each score has a 95% range. It comes from drawing whole sheets at random with repeats, because mistakes on one sheet belong together.
- **Zero is not never:** without a hidden mistake, the score says how large the real share can still be.

## Practice drawings

| Drawing | Holds |
| :-- | :-- |
| EX-01 | A bracket with a few of everything |
| EX-02 | Sizes, limits, boxed and bracketed sizes, two sizes close together |
| EX-03 | Fits, holes, threads, counterbore, spotface and countersink |
| EX-04 | GD&T frames with Ⓜ, a datum that is missing, and datums where none belongs |
| EX-05 | Hard cases: signs drawn as lines, two units, minutes, text at an angle, a hole table |
| EX-06 | Pages that are stored turned, and one with a cut margin |
| EX-07 | Letters drawn as lines. Without AI nothing can be read, and the reader must say so |

EX-02 to EX-07 are test sheets and not real parts. `make_practice.py` draws them and writes the answers from what it draws, never from a reader. A person has compared all seven answers with the drawings. Five sizes on them cannot be read without AI or a change of the format, and must be shown as not read.

## What the first 20 drawings hold

Tested on 20 CAD-exported PDFs from open hardware projects, against answers that a person has checked. The drawings are not in this folder, because most are under GPL-3.0.

| Held as text in the PDF | Result |
| :-- | --: |
| Numbers | 675 of 675 callouts |
| Symbols, such as Ø and ± | 150 of 177 |

This is what a reader without AI could reach, not what one has read. The 27 missing symbols are on 5 of the drawings, where they are drawn as lines: 14 Ø, 6 depth, 4 counterbore and 3 parallelism.

## Test sets

Three sets are kept apart. Keep your own drawings in a folder named `private`, which Git ignores:

| Set | Used for | Public |
| :-- | :-- | :-- |
| Practice | Building and trying things out | Yes, in this folder |
| Tuning | Setting the confidence score | No |
| Locked | The published score, on 50 drawings split between sheet metal and milled parts | No, so that models and rules cannot be fitted to it |

Every release will publish its score for each part type and each AI model, with its range. The number of wrong values that were not flagged is published too.

## Drawings that can be added

- Drawings you made yourself and agree to share under CC BY 4.0
- Public sample parts and open hardware projects whose licence allows it
- Generated drawings

Each file needs a recorded source and licence. **Customer or employer drawings are never accepted.** To offer one, use the [test drawing form](https://github.com/opentoolroom/opentoolroom/issues/new?template=test_drawing.yml).

**Licence:** [Apache-2.0](LICENSE) for code, [CC BY 4.0](../docs/LICENSE) for drawings
