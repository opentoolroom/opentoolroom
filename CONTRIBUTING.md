# Contributing to OpenToolroom

Thank you for helping. You do not need to write code: people who read drawings every day are the ones who know what gets missed.

> [!CAUTION]
> **Never share a confidential drawing.** Issues, discussions and pull requests are public and stay in the history. Share only drawings you own or have written permission to publish.

## What helps now

The project is before its first release. These help most today:

| You can | Where |
| :-- | :-- |
| Describe how you quote or inspect, and what gets missed | [Discussions](https://github.com/opentoolroom/opentoolroom/discussions) |
| Suggest an engineering check | [Check request](https://github.com/opentoolroom/opentoolroom/issues/new?template=check_request.yml) |
| Offer a drawing you own for the test set | [Test drawing](https://github.com/opentoolroom/opentoolroom/issues/new?template=test_drawing.yml) |
| Suggest a feature, part type or service | [Feature request](https://github.com/opentoolroom/opentoolroom/issues/new?template=feature_request.yml) |
| Fix a mistake in the documents | Open a pull request |

## Code contributions

Code opens up after version 0.0.1 is published. Until then, please open an issue before writing code, so your work is not lost when the structure changes.

When it opens, the rules depend on the folder:

- **Apache-2.0 folders** (`packages/core`, `packages/service-kit`, `packages/cad`, `packs`, `specs`, `benchmarks`, `examples`): add a sign-off line to each commit with `git commit -s`. It states that you have the right to submit the work, as described in the [Developer Certificate of Origin](https://developercertificate.org/).
- **AGPL-3.0 folders** (`packages/receive`, `services`, `apps`): a short contributor agreement will be needed. It is being prepared, and code for these folders cannot be merged before it is published.

[LICENSING.md](LICENSING.md) explains why the project uses two licences.

## Good first tasks after 0.0.1

- A new material, thread type or ISO 286 tolerance letter
- A rate-card template for a machine or process you know
- Labels in another language

Each one is small and has a clear test.

## Three project rules

1. **Data formats change only through a public proposal.** Open an issue with the reason, the new shape and an example before changing anything in `specs`.
2. **Every new reader, model or prompt ships with its accuracy score.** It is released only if it adds no unflagged wrong value on the locked test set.
3. **Nothing sends drawings to the cloud by default.**

## Pull requests

1. Fork the repository and create a branch from `main`.
2. Keep one change per pull request.
3. Add or update a test when you change a rule or a calculation. Name the standard and table it comes from, but do not paste text from a standard, because standards are copyrighted.
4. Run the repository check: `python scripts/check_repo.py`
5. Fill in the pull request form.

## Conduct

Everyone here follows the [code of conduct](CODE_OF_CONDUCT.md).
