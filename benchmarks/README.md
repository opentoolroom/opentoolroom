# Benchmarks

A fixed set of test drawings with the right answers, and a script that scores a reader against them.

> **Status:** the scoring script, the checking page and one example drawing are here. The public test set arrives with [0.0.2](../ROADMAP.md). There are no results yet.

## Use it

```bash
pip install -r benchmarks/requirements.txt

# Compare a reader's files with the right answers
python benchmarks/score.py benchmarks/practice my-output/ --mistakes

# See how much of the answers the PDF files hold as text
python benchmarks/pdf_text.py benchmarks/practice benchmarks/practice --missing

# Make a page where a person checks the answers against the drawings
python benchmarks/check_page.py benchmarks/practice benchmarks/practice
```

The checking page is one HTML file that works offline. It shows each value beside its place on the drawing and marks in orange what code could not confirm. Correct what is wrong, add what is missing, then press **Save my answers**. The saved file works with both scripts above. The page holds pictures of the drawings, so it is saved in `private`, which Git ignores.

Answers and reader output use the same format, [`DrawingDoc`](../specs/drawing-doc.schema.json). An answer file says `draft` until a person has compared it with the drawing, and `confirmed` after that.

The score keeps six kinds of mistake apart, because they cost a shop different amounts:

| Mistake | Meaning |
| :-- | :-- |
| Wrong, flagged | The value is wrong, and the reader asked for a check |
| Wrong, not flagged | The value is wrong, and nothing says so. The worst one |
| Missed, shown | The reader says that it could not read this place |
| Missed, hidden | The size is missing, and nothing says so |
| Invented, flagged | The value is not on the drawing, and the reader asked for a check |
| Invented, not flagged | The value is not on the drawing, and nothing says so |

The first checkpoint needs 90% of sizes right, and none of the three mistakes that nothing warns about. The score also shows how many right values carry a flag, and how much of each page the reader gave up on. A reader that flags everything, or marks the whole page as not read, helps nobody.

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
