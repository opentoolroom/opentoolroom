# Benchmarks

A fixed set of test drawings with the right answers, and a script that scores a reader against them.

> **Status:** the first test set and scoring script arrive with [0.0.2](../ROADMAP.md). There are no drawings or results here yet.

Three sets are kept apart:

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
