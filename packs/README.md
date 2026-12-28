# Part packs

One core reads every drawing. A part pack adds only what is different about one type of part, so a new type never changes the core.

> **Status:** the first three packs are planned for the [0.0.x releases](../ROADMAP.md). There is no code here yet.

| Pack | Status |
| :-- | :-- |
| [General](general) | Version 0.1, always on |
| [Sheet metal](sheet-metal) | Version 0.1 |
| [Solid milling](solid-milling) | Version 0.1 |
| Turning | Next |
| Plastic, jigs and fixtures, casting, welding, gears | By demand |

## What a pack holds

1. Signs that show which type of drawing it is
2. Extra things to read, such as bend lines or weld symbols
3. Extra engineering checks
4. Operations and their rate-card rows, for the quote service
5. Measuring suggestions, for the inspection service
6. Test drawings with the right answers

The app suggests a pack and the user confirms it. A part can use more than one, such as a bent bracket with a milled slot.

**Licence:** [Apache-2.0](LICENSE)
