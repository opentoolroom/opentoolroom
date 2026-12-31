# How to write right answers

Follow this page for every answer file, so that drawings answered months apart are scored the same way. The format is [`drawing-doc.schema.json`](../specs/drawing-doc.schema.json).

## First

1. Work from a picture of the drawing, large enough to read every digit. Do not look at the result of any reader before the answer is finished.
2. Go view by view, from the top left. Then go over the whole sheet a second time and look only for what is missing.
3. Copy what is printed. Never calculate, correct or complete it, also when the drawing is wrong.
4. When the drawing contradicts itself, for example a note and a view, keep what is printed at each place and say so in `remarks`.
5. In doubt, write the callout as well as you can and say what is unclear in `remarks`.

## What is one callout

- One size with everything that belongs to it: count, tolerance, fit, depth, counterbore, thread. A hole and its thread on two lines are one callout.
- The same size printed twice is two callouts.
- A GD&T frame is one callout for each row. A surface finish sign is one callout, also when it stands alone in a corner of the sheet.
- **No callouts:** the title block, tolerance and revision tables, notes, scales, names of views, item numbers, border zones, and sizes inside a sentence of the notes.
- Bend notes such as `UP 90° R 1.2` are no callouts yet. The format has no place for them before 0.0.5.
- A size in the last line of a note, such as `C0.5.` below "chamfer sharp edges", belongs to the note.
- Tables of sizes, such as a hole table, are not written as callouts. Name them in `remarks`.

- `FOR M4` or `For #8-32` behind a hole names the screw. It stays in `text` and is no thread.

## When a rule does not fit

- When something is a callout by one rule and none by another, write it as a callout and explain it in `remarks`.
- When the format cannot hold a printed value, use the first number and explain it in `remarks`. This is for every kind.
- When a field that the kind needs is not printed, use the kind that fits what is printed, and explain it in `remarks`. Never make up the field.

## Fields

| Printed | Fields |
| :-- | :-- |
| `25.0`, `25,0`, `.438` | `size` exactly as printed, as text. The kind is `length` |
| `Ø25`, `25 DIA` | `diameter` |
| `R5`, `SR5`, `TRUE R5` | `radius` |
| `45°` | `angle`, size `45` without the sign |
| `2x45°` | `chamfer`, size `2`, angle `45` |
| `4x Ø5`, `Ø5 (X4)`, `R5 x 4`, `Ø5 4 PL` | `count` 4. Left out when nothing is printed |
| `2X 2x R5` | `count` is the product, 4. `remarks` explains it |
| `0` at the start of a row of sizes | `length`, size `0` |
| `2-Ø5`, `2-R3`, `2-M4`, `2-C1` | The number before the dash is `count`. The same for `2- 3.4 THRU`. For `2-20.0` alone the drawing must show whether it is a count, and `remarks` says so |
| `C1.0` | `chamfer`, size `1.0`, angle `45` (sheets after JIS or GB) |
| `T=2.0` | `length`, size `2.0` |
| `4.5 X 9.0 THRU`, a slot | One `length` with the first size, `through` true. `text` holds both, and `remarks` says so |
| `℄ 6.0` | `length`, size `6.0`. The sign stays in `text` |
| `±0.1` | `upper` `+0.1`, `lower` `-0.1` |
| `+0.2` over `0` | `upper` `+0.2`, `lower` `0`, with the signs as printed |
| `20 -0.013`, one limit alone | Only the size, `20`. `text` holds the limit, and `remarks` says so |
| `□30` | `length`, size `30`. The sign stays in `text` |
| `25.02` over `24.98` | `limits` with `upper` and `lower`, and no `size` |
| `H7`, `6H`, `2B` | `fit` |
| `M8x1.25` | `thread`, size `8`, pitch `1.25` |
| `1/4-20 UNC`, `2-56 UNC` | `thread`, size is the first number, and `remarks` explains it |
| `Ø3.3 THRU` over `M4x0.7` | One `thread`, size `4`, with `drill` `3.3` |
| `M4` over `Ø3.3`, the thread first | The same, one `thread` with `drill` |
| `THRU`, also when a depth sign stands before it | `through` true |
| `BACK`, `REVERSE SIDE`, `INSERT A SLEEVE` beside a hole | They stay in `text` |
| `↧8`, `8 DEEP` | `depth` `8`. With `MIN` also `depth_minimum` true |
| `Ø4 +0.012/0 ↧6±0.02` | A tolerance behind the depth belongs to the depth: `depth_upper` `+0.02` and `depth_lower` `-0.02` |
| `⌴Ø10↧5`, `SF Ø10` | `counterbore` with `diameter` and `depth` |
| `⌵Ø10 x 90°`, `CSK 90°`, `82° countersink` | `countersink` with `diameter` and `angle`, or only the one that is printed |
| `TYP` | `typical` true |
| Box around a size | `mark` `boxed` |
| `(25)`, `25 REF`, or a star that the notes explain as reference | `mark` `bracketed` |
| `25.4 [1.00]` | Only the main number, the one in front of the brackets. `unit` is the unit of that number, also when the title block says another one: then say so in `remarks` |
| `⌖ Ø0.2 Ⓜ A B` | `gdt`, `characteristic`, `size`, `diameter_zone` true, `datums`, and `modifiers` with the place of each sign: `tolerance` or the datum letter |
| `Ra 1.6` | `surface_finish`, size `1.6` |
| Hardware with a part number, such as `4x STANDOFF 3.5M3-3` | `hardware`, with `count` |

`text` is the whole callout on one line. Two lines are joined with ` / `, an upper and a lower limit with `/`.

## The rest of the record

- `box`: left, top, right and bottom in points from the top left of the page as a person sees it. A small box around the middle of the text is enough, 10 points wide and high.
- `unit`: as printed. When nothing is printed, measure one size on paper with the scale, and write in `remarks` how the unit was found. When there is nothing to measure either, write `mm` and say in `remarks` that it is not known.
- `title_block`: only fields that are printed. An empty field is left out. The same information counts also when it is printed outside the title block, for example in the notes. A scale that is printed only at one view is not the scale of the sheet: leave `scale` out and say so in `remarks`.
- `datums`: every datum letter in a box with a triangle.
- `checked`: `draft` until a person has compared every callout with the drawing.
