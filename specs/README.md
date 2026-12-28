# Data formats

The parts of OpenToolroom talk to each other only through the formats in this folder, published as JSON Schema. Any part can be replaced as long as it reads and writes the same format.

> **Status:** the first draft arrives with [0.0.1](../ROADMAP.md). There are no schemas here yet.

| Record | Made by | Holds |
| :-- | :-- | :-- |
| `Job` | User | Customer, reference, due date, parts, missing information |
| `Part` | User | Name, number, quantities, revisions |
| `PartRevision` | User | Revision letter and its source files |
| `DrawingDoc` | Core reader | Title block, callouts, notes, scores, flags, reader and model used |
| `PackData` | Part pack | Values special to one part type, such as bends or pockets |
| `GeometryFacts` | CAD reading | Outer size, volume, holes, thickness, bends, cut length |
| `Correction` | Reviewer | Old value, new value, who and when |
| `Approval` | Reviewer | A numbered copy of the values that never changes, who and when |
| `RateCard` | Shop's Excel file | Materials, machines, operation times, outside processes |
| `ProcessPlan` | Quote service | Stock size, operations, minutes |
| `CostEstimate` | Quote service | Price at each quantity, with every line behind it |
| `ServiceRun` | Any service | The approved copy it used, inputs, settings version, result, output files |

## Rules

- Numbers are stored as text with their unit, exactly as printed, because 25.0 is not the same as 25.
- Positions are in points from the top left of the page, after any rotation.
- Calculated lengths are in mm, mass in kg, time in minutes, and money in whole paise (or the smallest unit of the currency) with a currency code.
- Every record stores its own version number, so old files keep opening after an update.
- A small update only adds fields. A big one ships with a converter.
- A change starts as a public proposal in an [issue](https://github.com/opentoolroom/opentoolroom/issues/new/choose).

**Licence:** [Apache-2.0](LICENSE)
