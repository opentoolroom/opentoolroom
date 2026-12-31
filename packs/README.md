# Part packs

The [core](https://github.com/opentoolroom/opentoolroom/tree/main/packages/core) reads what is printed. A pack holds the engineering rules: it calculates limits and says what a person should look at. A part pack adds only what is different about one type of part, so a new type never changes the core.

> **Status:** the first three packs are part of version [0.0.1](https://github.com/opentoolroom/opentoolroom/blob/main/ROADMAP.md). `opentoolroom_packs.check_drawing` runs the general pack, and then the one for the type of part.

| Pack | Status |
| :-- | :-- |
| [General](https://github.com/opentoolroom/opentoolroom/tree/main/packs/general) | Version 0.1, always on |
| [Sheet metal](https://github.com/opentoolroom/opentoolroom/tree/main/packs/sheet-metal) | Version 0.1 |
| [Solid milling](https://github.com/opentoolroom/opentoolroom/tree/main/packs/solid-milling) | Version 0.1 |
| Turning | Next |
| Plastic, jigs and fixtures, casting, welding, gears | By demand |

## What a pack can hold

Today the packs hold number 1 and number 3. The rest comes with its release.

1. Signs that show which type of drawing it is
2. Extra things to read, such as bend lines or weld symbols
3. Extra engineering checks
4. Operations and their rate-card rows, for the quote service
5. Measuring suggestions, for the inspection service
6. Test drawings with the right answers

The app suggests a pack and the user confirms it. A part can use more than one, such as a bent bracket with a milled slot.

**Licence:** [Apache-2.0](https://github.com/opentoolroom/opentoolroom/blob/main/packs/LICENSE)
