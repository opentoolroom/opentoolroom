# Sheet metal pack

Adds what is special about sheet metal drawings.

> **Status:** the first checks are part of version [0.0.1](../../ROADMAP.md). The code is in [`src/opentoolroom_packs/sheet_metal`](../src/opentoolroom_packs/sheet_metal).

It is used when the notes on the sheet name bends, a K-factor or a flat pattern. A flat plate without such words is checked like a milled part. The result says which one was used.

| Check | Why |
| :-- | :-- |
| A hole or thread with a depth | Holes in sheet metal nearly always go through |

## What will be here (0.0.5)

- Reads thickness, bends, inserts and flat pattern size
- Checks bend radius, short flanges and holes near a bend
- Operations for quoting: laser cutting, bending, inserts, coating (0.0.5)

**Built with:** Python<br>
**Licence:** [Apache-2.0](../LICENSE)
