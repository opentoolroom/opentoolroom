# General pack

Checks what is common to all mechanical drawings. It is always on.

> **Status:** part of version [0.0.1](../../ROADMAP.md). The code is in [`src/opentoolroom_packs/general`](../src/opentoolroom_packs/general).

```python
from opentoolroom_core import read_drawing
from opentoolroom_packs import check_drawing

drawing = read_drawing("bracket.pdf", check=check_drawing)
```

It adds calculated limits in `checks` and doubts in `flags`. It never changes what is printed.

| Check | From |
| :-- | :-- |
| Limits of fits such as H7 and g6, up to 500 mm, grades 5 to 13 | ISO 286-1:1988 and 2010, which have the same values here |
| Limits of sizes without a tolerance | ISO 2768-1:1989, or the note on the sheet |
| Thread sizes and pitches up to M39 | ISO 261:1998 |
| Counterbores and countersinks that are not wider than their hole, and unusual countersink angles | Geometry and common screws |
| Datums that are missing, or printed where none belongs | ISO 1101, ISO 5459 |

## Good to know

- Boxed and bracketed sizes never take a general tolerance.
- An angle gets no limits, because its general tolerance depends on the length of its shorter side.
- ISO 2768 has a new edition from 2026. Its tables are not here yet, so a drawing that names it gets no calculated limits.
- The limits of a fit say nothing about form. Under ISO 286-1:2010 the envelope requirement applies only when the drawing shows Ⓔ.
- What is not in the tables gets a flag, never a guess.

**Built with:** Python<br>
**Licence:** [Apache-2.0](../LICENSE)
