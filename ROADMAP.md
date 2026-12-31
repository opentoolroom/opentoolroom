# Roadmap

Work moves by release, with no dates. A release goes out when its conditions are met. Version 0.1 is fixed. Everything after it is a menu, chosen by what users ask for.

## Now: the way to 0.1

| Release | What it does | Status |
| :-- | :-- | :-- |
| **0.0.0 Groundwork** | 20 drawings with right answers, a test of what their PDF text holds, and the first data formats | Done |
| **0.0.1 Reader** | A CAD-exported PDF of a sheet metal or milled part becomes a checked Excel sheet, from the command line, with no AI. Common symbols drawn as lines, such as Ø, are recognised by their shape. It says what it could not read | Working on it now <!-- before-release --> |
| **0.0.2 AI reading** | Scans, photos and the remaining drawn symbols work, scanned callouts are read twice, and the accuracy test compares models | Planned |
| **0.0.3 Receive and review** | Upload in the browser, correct values on the drawing, approve, with history and backup | Planned |
| **0.0.4 Inspection** | Ballooned PDF and inspection sheet, the first service on the service kit | Planned |
| **0.0.5 Sheet metal quote** | Rate card, several quantities, PDF and Excel | Planned |
| **0.0.6 Milled quote** | The milling rules, on the same rate card | Planned |
| **0.0.7 Optional 3D and DXF** | Extra facts from a STEP or DXF file, and a comparison with the drawing | Planned |
| **0.1.0 Public release** | Simple install, guides, sample jobs, published accuracy | Planned |

The next release starts only when the one before it is complete.

### What the groundwork gave

- [x] First data format, [`DrawingDoc`](specs/drawing-doc.schema.json)
- [x] Scoring script and PDF text test, in [`benchmarks`](benchmarks)
- [x] Right answers for 20 drawings, checked by a person
- [x] A page for checking answers against the drawings

### The first checkpoint

Work moves past 0.0.1 only if the reader finds at least 90% of the printed sizes on CAD-exported PDFs in the first 20 drawings, and shows every miss as not read. If it does not, AI reading comes earlier.

### Conditions for releasing 0.1

- [ ] Someone who has never seen it installs it and gets a quote and an inspection sheet without help
- [ ] The accuracy targets below are met on the 50 locked test drawings
- [ ] Three shops each run 10 of their own drawings, and every wrong value that had no flag is fixed or now gets one
- [ ] It installs on Linux. Windows and macOS are tested after 0.1

### Accuracy targets

These are targets, not results. Real scores will be published with each release. F1 combines missed values and wrong values in one number from 0 to 1. Each score will be shown with its range, and the time with the computer and AI model it was measured on.

| Measure | Version 0.1 | Version 1.0 |
| :-- | --: | --: |
| Title block, F1 | 0.90 | 0.95 |
| Dimensions and tolerances, F1 | 0.85 | 0.95 |
| GD&T frames, F1 | 0.75 | 0.90 |
| Values scored 0.9 or higher that are right | 95% | 98% |
| Time for one A3 sheet | 60 s or less | 30 s or less |

The count of wrong values that were **not** flagged is published too. It matters most, because an unflagged mistake becomes scrap.

## From one PC to a company

The same code and data formats run at every size.

| Version | What it adds |
| :-- | :-- |
| **0.2 Office server** | Docker Compose, PostgreSQL, accounts, basic roles, tested restore |
| **0.3 Connect** | Email, MCP server, services written by others |
| **0.5 Enterprise** | Single sign-on, Kubernetes, offline install, signed images, monitoring, load test |
| **1.0** | Data formats frozen, accuracy targets met, outside security test |

Some company features after 0.1, such as single sign-on and audit reports, may be paid. [LICENSING.md](LICENSING.md#what-stays-free-and-what-may-be-paid) says what always stays free.

## After 0.1: each part grows by itself

| Part | Next | Later |
| :-- | :-- | :-- |
| Receive | Watched folder, email, list of missing information | WhatsApp, import of old jobs |
| Core reader | Many sheets, hole tables, parts lists | Small model trained on permitted drawings |
| Part packs | Turning | Plastic, jigs and fixtures, casting, welding, gears |
| 3D and DXF | Unfold bent STEP parts into a flat pattern | Read tolerances stored in the model |
| Review | Phone layout, Hindi and Marathi labels | Approval by two people, audit reports |
| 3D viewer | View and measure STEP files in the browser | Link a dimension on the drawing to its face on the model |
| Quote | Letterhead, quote numbers, GST lines | Tune times from past jobs, accounting export |
| Inspection | AS9102 Form 3, PPAP layout | CMM results import, SPC charts |
| Platform | MCP server so AI agents can read a drawing | Several plants, no single point of failure |

New services can be added beside these without changing the core: revision compare, similar-part search, process plan, DFM review, and PFMEA and control plan drafts.

## Version 1.0

Version 1.0 comes when the data formats are frozen, the 1.0 accuracy targets are met, an outside security test is passed, upgrades keep old jobs working, and at least one service was written by someone outside the project.

## How the next item is picked

1. A wrong value that was not flagged, or a wrong calculation, always goes first.
2. Then the item most users ask for, or one a contributor offers to build.
3. Work that fits the current data formats is preferred. A format change needs a public proposal.
4. At most two parts move at the same time.

Want something moved up? Add a 👍 to its issue, or [open a new one](https://github.com/opentoolroom/opentoolroom/issues/new/choose).
