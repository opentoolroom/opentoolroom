# Changelog

All notable changes are listed here. The layout follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.0.1] - 2026-12-31

The first version that reads drawings.

### Added

- `opentoolroom read` turns a CAD-exported PDF, or a folder of them, into an Excel sheet and a `DrawingDoc` JSON file. It works offline and without AI. `read_drawing(path)` does the same from Python
- Reads sizes, tolerances, fits, threads, holes, chamfers, surface finish, GD&T frames, notes and the title block, also when common signs such as Ø are drawn as lines
- Calculates limits from ISO 286 fits and ISO 2768-1 general tolerances, and checks threads, holes and datums
- Flags doubtful values with a reason, and lists the places that were not read
- Six more practice drawings with answers, and more ways to score a reader

### Changed

- `DrawingDoc` 0.1.1 has new fields for limit sizes, countersinks, depth tolerances, GD&T modifiers, calculated limits and how a value was read. Numbers such as `.438` are allowed

### Known limits

- Tested on Linux only. Windows and macOS follow after 0.1
- Not read yet: scans, photos, hole tables, inch fractions, unified threads and less common signs drawn as lines
- In the last test, 304 of 308 sizes on 20 unseen drawings were right (98.7%), and every mistake was flagged or listed. Two earlier tests had 3 mistakes and 1 mistake without a flag, so check every sheet. All drawings are of one kind, from [MechAtlas](https://huggingface.co/datasets/XUXU666/MechAtlas) by XUXU666 (CC BY 4.0). Others will score lower

## [0.0.0] - 2026-12-28

Groundwork. There is no app yet.

### Added

- Project README, roadmap, architecture guide, technology page and project website
- Licences and folder layout for every planned package
- First draft of the `DrawingDoc` data format as JSON Schema
- Scoring script, PDF text test, checking page and one example drawing with its answers in `benchmarks`
- Issue forms, contributor guide, code of conduct and security policy

[Unreleased]: https://github.com/opentoolroom/opentoolroom/compare/v0.0.1...main
[0.0.1]: https://github.com/opentoolroom/opentoolroom/releases/tag/v0.0.1
[0.0.0]: https://github.com/opentoolroom/opentoolroom/releases/tag/v0.0.0
