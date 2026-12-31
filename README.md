<div align="center">

<a href="https://deepakbuildsai.com/opentoolroom/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo-light.svg" alt="OpenToolroom" width="400">
  </picture>
</a>

<br>
<br>

**Mechanical drawings in. Checked data out.**

A free, open-source app that reads a drawing with AI, checks every value with engineering rules,<br>
and shows you what to look at before you quote or inspect.

[![Status: in development](https://img.shields.io/badge/status-in%20development-FFB000?style=flat-square)](ROADMAP.md)
[![Next release: 0.0.1](https://img.shields.io/badge/next%20release-0.0.1-1446C8?style=flat-square)](ROADMAP.md)
[![App: AGPL-3.0](https://img.shields.io/badge/app-AGPL--3.0-1446C8?style=flat-square)](LICENSING.md)
[![Core: Apache-2.0](https://img.shields.io/badge/core-Apache--2.0-1446C8?style=flat-square)](LICENSING.md)
[![Checks](https://img.shields.io/github/actions/workflow/status/opentoolroom/opentoolroom/checks.yml?branch=main&style=flat-square&label=checks)](https://github.com/opentoolroom/opentoolroom/actions/workflows/checks.yml)

[Website](https://deepakbuildsai.com/opentoolroom/) &nbsp;•&nbsp;
[Project guide](https://opentoolroom.github.io/opentoolroom/) &nbsp;•&nbsp;
[Architecture](docs/architecture.md) &nbsp;•&nbsp;
[Roadmap](ROADMAP.md) &nbsp;•&nbsp;
[Contributing](CONTRIBUTING.md)

</div>

<br>

![Sample drawing of a milled mounting plate. Each callout is boxed and listed beside the drawing with its tolerance. The thread 2x M8x1.5 is flagged because 1.5 is not an ISO pitch for M8.](assets/drawing-to-data.svg)

<p align="center"><sub>Illustration of the planned review screen, with sample data.</sub></p>

> [!IMPORTANT]
> **Version 0.0.1 is being tested and is not on PyPI yet.** You can [run it from the source](#try-it). <!-- before-release -->
> To hear about each release, choose **Watch → Custom → Releases** at the top of this page.

## Try it

The first version is a command. It turns a PDF that a CAD program exported into an Excel sheet, on your own computer, without AI and without internet.

**1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/)**, a free tool that also brings the right Python.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Windows and macOS are not tested yet. They come after version 0.1. To try it on Windows, run `winget install --id=astral-sh.uv -e` in PowerShell. Then close the window and open a new one.

**2. Install OpenToolroom.**

```bash
uv tool install opentoolroom
```

Until 0.0.1 is on PyPI, use the source instead. You need Git for this: <!-- before-release -->

```bash
git clone https://github.com/opentoolroom/opentoolroom
cd opentoolroom
uv tool install ./apps/server
```

If your computer does not know the command `opentoolroom` afterwards, run `uv tool update-shell` and open a new window.

**3. Read a drawing.** Use your own PDF, or download our [example bracket](benchmarks/practice/EX-01_example_bracket.pdf). Run this in the folder where the file is:

```text
$ opentoolroom read EX-01_example_bracket.pdf
EX-01_example_bracket.pdf, 1 page, A4, mm
  10 values read, 1 needs a look, 0 places not read
  Not read from the title block: projection. Look on the sheet
  Saved EX-01_example_bracket.xlsx and EX-01_example_bracket.json
An engineer must check these values before use.
```

**4. Open the Excel sheet.** Yellow rows need a look, and the last column says why. The sheet `Not read` lists every place that you must read yourself.

| Version 0.0.1 reads | It does not read yet, and says so |
| :-- | :-- |
| Sizes, tolerances, fits, radii, angles, chamfers | Scans, photos, and PDF files without text |
| Metric threads, counterbores, countersinks | Inch fractions, and threads such as 1/4-20 UNC |
| GD&T frames and datums that are text | Some GD&T signs that are drawn as lines |
| Title block and notes | Hole tables, parts lists, bends and thickness |

**How well does it read?** On 20 drawings it had never seen, 304 of 308 sizes were right (98.7%), and the other 4 were flagged or listed as not read. Two earlier tests had 3 mistakes and 1 mistake without a flag, so it can still happen. After the last test we added a small rule for a depth with its own tolerance, and warnings for title block fields that were not read. These sheets are all of one kind, from the [MechAtlas](https://huggingface.co/datasets/XUXU666/MechAtlas) dataset (CC BY 4.0), and have almost no GD&T. An AI wrote the right answers before the test, and an engineer confirmed them afterwards. Expect lower scores on other drawings, so check every sheet.

It is made for sheet metal and milled parts, and tested on Linux only. Your drawing never leaves your computer.

## What is OpenToolroom?

Many shops still type sizes, tolerances and threads from a PDF into a quote or an inspection sheet by hand. It is slow, and one misread digit can turn a part into scrap.

OpenToolroom reads the drawing once and gives you data you can check, correct and use again. It is meant for machine shops, quality engineers, and developers who build tools for them.

It follows three rules:

| Rule | What it means |
| :-- | :-- |
| **AI copies what is printed** | It never calculates, guesses or fills in a missing value. |
| **Code does every calculation** | Fits, tolerances and prices come from plain, tested rules that you can read. |
| **An engineer approves the result** | Doubtful values are flagged first. Nothing goes to a customer by itself. |

## Planned for version 0.1

- **Reads PDFs, scans and phone photos.** PDF text comes first, because its digits are exact. AI reads scans, photos and drawn symbols.
- **Shows what it could not read.** Any text area that was missed stays visible until you read or dismiss it.
- **Checks against ISO rules.** Covers ISO 286 fits, ISO 2768 general tolerances, metric threads and GD&T datums.
- **Scores every value.** You review the doubtful ones instead of everything.
- **Shows each value on the sheet.** Click a value and see where it was read.
- **Makes an inspection sheet** and a ballooned PDF with matching numbers.
- **Makes a quote** from your own Excel rate card, with every line open to change.
- **Uses STEP and DXF if you have them** to double-check the drawing. They are never required.
- **Runs on your own computer**, with a local AI model or a hosted one.

Version 0.1 covers **sheet metal** and **solid milled** parts.

<details>
<summary><b>What version 0.1 will not do</b></summary>

<br>

- Read a drawing with no human review
- Build a 3D model from a 2D drawing
- Open DWG files (export them to PDF first)
- Quote turned, plastic, cast or welded parts, which come later as part packs

</details>

## How it works

![Architecture diagram with five steps: receive, read and check, review, services and results, all running on one server.](assets/architecture.svg)

Each step passes a written, versioned data format to the next, so any part can be replaced without touching the others. Read the [architecture guide](docs/architecture.md) for the details and the [technology page](docs/technology.md) for what it is built with.

### What it checks

| Check | What it catches |
| :-- | :-- |
| ISO 286 fit against the printed tolerance | Wrong fit or misread digit |
| General tolerance: the sheet's own note, or ISO 2768 | Sizes with no printed tolerance get the right one |
| Metric thread size and pitch | Misreads such as M8x1.5 or M11 |
| Tolerance size against nominal | Decimal point errors |
| GD&T datums exist on the sheet | Missing or wrong datum letter |
| AI value missing from the PDF's own text | Values the model invented |
| Material, revision and general tolerance present | Incomplete drawings |
| Boxed and bracketed sizes | Exact and reference sizes never get a general tolerance |
| Every text area is read or dismissed | Missed callouts |

### What you get back

Every value keeps its printed text, its place on the sheet, how it was read and why it was flagged. This is one record:

```json
{
  "id": "bracket-001",
  "page": 1,
  "box": [100.0, 88.0, 141.5, 97.0],
  "text": "2x M8x1.5",
  "kind": "thread",
  "count": 2,
  "size": "8",
  "pitch": "1.5",
  "read_by": "text",
  "flags": ["1.5 is no pitch of ISO 261 for M8"]
}
```

Numbers are kept as text, because 25.0 on a drawing is not the same as 25. The first draft of the format is in [`specs`](specs) as JSON Schema.

## Your choice of AI

The model is a setting. Pick one that runs on your computer and your drawings never leave it.

| Option | Runs | Drawing leaves your computer |
| :-- | :-- | :-- |
| No AI, PDF text only | On your computer | No |
| Ollama, vLLM, LM Studio | On your computer | No |
| Claude, OpenAI, Gemini, OpenRouter | Hosted | Yes. The app says who receives it before it is sent |

Which model reads drawings best is not known yet. Every release will publish its score on a locked set of 50 test drawings, including the wrong values that were **not** flagged.

## Part packs

One core reads every drawing. A part pack adds what is special about one type of part, so new types never change the core.

| Pack | Adds | Status |
| :-- | :-- | :-- |
| **General** | Sizes, fits, threads, title block, notes | Version 0.1, always on |
| **Sheet metal** | Thickness, bends, inserts, flat pattern | Version 0.1 |
| **Solid milling** | Pockets, slots, counterbores, hole tables | Version 0.1 |
| **Turning** | Diameters, grooves, tapers, centre holes | Next |
| **Plastic, jigs and fixtures, casting, welding, gears** | Rules of each process | By demand |

## Roadmap

Work moves by release, not by date. Each release does something useful by itself.

- [x] **0.0.0 Groundwork.** 20 drawings with right answers, a test of what their PDF text holds, and the first data formats.
- [ ] **0.0.1 Reader.** A CAD-exported PDF becomes a checked Excel sheet from the command line, with no AI. It says what it could not read. *Working on it now.* <!-- before-release -->
- [ ] **0.0.2 AI reading.** Scans, photos and the remaining drawn symbols work, and a test compares how well each AI model reads.
- [ ] **0.0.3 Receive and review.** Upload in the browser, correct values on the drawing, and approve them.
- [ ] **0.0.4 Inspection.** Ballooned PDF and inspection sheet.
- [ ] **0.0.5 Sheet metal quote.** Prices from your own rate card.
- [ ] **0.0.6 Milled quote.** The same rate card, with milling rules.
- [ ] **0.0.7 Optional 3D and DXF.** Extra facts from a STEP or DXF file, compared with the drawing.
- [ ] **0.1.0 Public release.** Simple install, guides, sample jobs and published accuracy.

The [full roadmap](ROADMAP.md) has the accuracy targets, the release conditions and what comes after 0.1.

## Repository layout

The reader is in `packages/core` and `packs`, and its command in `apps/server`. The other folders wait for their release. Each folder has a short guide to what belongs in it.

```text
opentoolroom/
├── packages/
│   ├── core/          Reads callouts, checks and scores them
│   ├── receive/       Uploads, file checks, sorting into jobs
│   ├── service-kit/   The contract for writing a service
│   └── cad/           Optional STEP and DXF reading
├── packs/             One folder per part type
├── services/
│   ├── quote/         Prices a part from an Excel rate card
│   └── inspection/    Ballooned PDF and inspection sheet
├── apps/
│   ├── server/        API, job queue, storage
│   └── web/           Dashboard and review screen
├── specs/             Data formats as JSON Schema
├── benchmarks/        Test drawings, right answers, scoring
├── examples/          A small sample service to copy
└── docs/              Project guide, architecture and technology
```

## Contributing

You can help without writing code:

- **Tell us how you work.** [Share how you quote or inspect](https://github.com/opentoolroom/opentoolroom/discussions) and which details get missed.
- **Suggest a check** that would have saved you a scrapped part. [Open a check request](https://github.com/opentoolroom/opentoolroom/issues/new?template=check_request.yml).
- **Share a drawing you own** for the public test set. [Offer a test drawing](https://github.com/opentoolroom/opentoolroom/issues/new?template=test_drawing.yml).

Please read [CONTRIBUTING.md](CONTRIBUTING.md) first, and follow the [code of conduct](CODE_OF_CONDUCT.md).

> [!CAUTION]
> Never upload a customer's or employer's drawing to an issue, a discussion or a pull request. Everything here is public.

## Licence

OpenToolroom is free for everyone, including inside a business. Everything on the [roadmap](ROADMAP.md) up to 0.1.0 is free and open source. Some later extras may be paid, as listed in [LICENSING.md](LICENSING.md#what-stays-free-and-what-may-be-paid).

| Part | Licence | In plain words |
| :-- | :-- | :-- |
| Core reader, part packs, CAD reading, data formats, service kit | [Apache-2.0](packages/core/LICENSE) | Use it anywhere, even inside closed products |
| Server, dashboard, receiving, quote and inspection | [AGPL-3.0](LICENSE) | Free to use and change. If you offer a changed version to others, you share your changes |
| Guides and test drawings | [CC BY 4.0](docs/LICENSE) | Reuse with credit |

[LICENSING.md](LICENSING.md) has the folder-by-folder list and the rules for the name and logo.

## Contact

- **Questions and ideas:** [GitHub Discussions](https://github.com/opentoolroom/opentoolroom/discussions)
- **Security problems:** report them privately, as described in [SECURITY.md](SECURITY.md)
- **Anything else:** [hello@deepakbuildsai.com](mailto:hello@deepakbuildsai.com?subject=OpenToolroom)

OpenToolroom is started and maintained by [Deepak Bhole](https://deepakbuildsai.com/).
