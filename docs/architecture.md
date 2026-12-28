# Architecture

> This describes the design for version 0.1. The code arrives release by release, as listed in the [roadmap](../ROADMAP.md).

A drawing moves through five steps. Each one hands the next a written data format, so any step can grow or be replaced without touching the others.

![Architecture diagram with five steps: receive, read and check, review, services and results, all running on one server.](../assets/architecture.svg)

The tools behind it, and why they were chosen, are on the [technology page](technology.md).

## Six design rules

1. **Formats first.** Parts talk only through written, versioned [data formats](../specs), never through each other's internals.
2. **Every part can be swapped.** Reader, AI model, checker and exporter each sit behind a small interface.
3. **Traceable.** Every value keeps its page, its position on the sheet and how it was read. Every price keeps its rate-card row.
4. **Repeatable.** The same inputs give the same quote. Each result stores the app, model, prompt and rate-card versions it used.
5. **Fixed units.** Calculated lengths in mm, mass in kg, time in minutes, money in whole paise with a currency code. The printed number and unit are always kept beside them.
6. **No silent guesses.** Anything uncertain is flagged for a person. Nothing is sent to a customer automatically.

## How a drawing is read

PDFs exported from CAD often hold real text. The digits in it are exact, but symbols such as Ø, ± and GD&T signs are often drawn as lines and missing from the text. The core uses the text first, then checks the shapes beside it, and calls an AI model for scans, photos and drawn symbols.

```mermaid
flowchart LR
    F[PDF, scan or photo] --> T[Read PDF text]
    F --> A[Read picture with AI]
    T --> P[Parse callouts]
    A --> P
    P --> C[Check and score]
    M[STEP or DXF, optional] -.-> C
    K[Part pack] -.-> P
    K -.-> C
    C --> R[Engineer reviews]
    R --> D[(Approved copy)]
    D --> I[Inspection]
    D --> Q[Quote]
```

1. **Open the file.** Accept PDF, PNG, JPG and TIFF, and give a clear error for a damaged file.
2. **Read PDF text.** Group characters into callouts, including vertical text, stacked tolerances and feature control frames. Flag any number beside a shape that the text does not explain.
3. **Read pictures with AI.** Code finds the text areas and sends each one as a small picture, so its position comes from code. The model copies what is printed. It writes `?` for a character it cannot read.
4. **Parse.** Plain code turns `4x Ø6.6 THRU` or `Ø25 H7` into count, size, tolerance and type.
5. **Check.** Engineering rules look for mistakes. Boxed and bracketed sizes never get a general tolerance.
6. **Compare.** Scanned callouts are read twice, with a different crop or model. Any difference becomes a flag.
7. **Review.** The engineer sees each value beside its place on the sheet, then accepts or corrects it. Text areas that nobody read are shown too, and approval waits until each one is read or dismissed.

## Confidence score

Each value gets a score from 0 to 1, built from three signals: whether separate readings agree, whether the engineering checks passed, and how clear the picture is. A model's own confidence is not used, because not every provider gives it. A failed check always sends the value to review, whatever its score.

The score is tuned on its own set of drawings and never on the locked test set, with the aim that 0.9 means right about 9 times out of 10.

## Approval

Approving a part makes a numbered copy of its values that never changes. Quotes and inspection sheets are made only from an approved copy and keep its number. If a value changes later, a new copy gets a new number, and older results are marked out of date.

The raw answer of the AI model is stored with each reading, so an old result can be explained without asking the model again. Corrections and balloon numbers are kept when a drawing is read again.

## When something fails

- Work runs as tasks. A failed task is tried three times, then a person sees it.
- Each file is opened in a separate process, so a bad file cannot stop the others.
- Original files never change.
- A backup is made before every upgrade.

## Optional 3D and DXF

A STEP or DXF file is never required. When there is one:

- A size found in the model raises the score of the matching value on the drawing.
- A size with no match gets a flag.
- A hole in the model with no callout on the drawing is shown as a possible miss.
- If the two disagree, the engineer decides. The model may be from another revision.

The drawing stays in charge of tolerances, threads, finish and notes, because most 3D files do not hold them.

## Services

A service is a small Python package that does three things:

1. **Suggest:** draft its inputs from the drawing, such as stock size and operations.
2. **Run:** take the edited inputs and return tables, totals and warnings.
3. **Make files:** produce a PDF or Excel file.

The dashboard finds installed services by itself and draws a standard form and result page for each. A service receives an approved copy of the values and returns data and files. It never opens the database.

### How the quote is calculated

The unit price at quantity $q$ comes from the shop's own rate card:

```math
P(q) = \left(M + \sum_i t_i r_i + \frac{S}{q} + O + I\right)(1 + h)(1 + m)
```

| Symbol | Meaning |
| :-- | :-- |
| $M$ | Material per piece |
| $t_i$, $r_i$ | Minutes and machine rate per minute for each operation |
| $S$ | Setup cost for the batch |
| $O$ | Outside processes per piece, or the minimum lot charge divided by $q$ when that is higher |
| $I$ | Inspection and packing |
| $h$, $m$ | Overhead and markup. A 20% markup is a 16.7% margin, so the app shows both |

## API

This is the planned shape and may change before 0.1.

| Call | Purpose |
| :-- | :-- |
| `POST /api/v1/receive` | One entry point: takes files and message text, returns a job |
| `POST /api/v1/jobs` | Create a job |
| `POST /api/v1/jobs/{id}/parts` | Upload a drawing and start reading it |
| `GET /api/v1/parts/{id}` | Status, DrawingDoc and flags |
| `PATCH /api/v1/parts/{id}/callouts/{cid}` | Correct or accept a value. Checks run again |
| `GET /api/v1/services` | List installed services |
| `POST /api/v1/parts/{id}/approve` | Approve the values and make a numbered copy |
| `POST /api/v1/parts/{id}/services/{sid}/run` | Run a service on an approved copy |
| `GET /api/v1/runs/{id}/files/{fid}` | Download a PDF or Excel file |
| `GET /api/v1/providers` | Which AI models are ready to use |
