# Solid milling pack

Adds what is special about solid milled parts.

> **Status:** the first checks are part of version [0.0.1](../../ROADMAP.md). The code is in [`src/opentoolroom_packs/solid_milling`](../src/opentoolroom_packs/solid_milling).

It is also used when a drawing does not say what type of part it shows.

| Check | Why |
| :-- | :-- |
| The drill does not fit its metric thread | Below the basic minor diameter the tap breaks. Above size minus 0.4 pitch the thread is too shallow |
| A thread more than 4 times as deep as its size | Possible, but a misread depth is more likely |

## What will be here

- Reads pockets and slots
- Checks deep pockets with a small corner radius, deep small holes and missing hole positions
- Operations for quoting: facing, pockets, drilling, tapping, reaming (0.0.6)

**Built with:** Python<br>
**Licence:** [Apache-2.0](../LICENSE)
