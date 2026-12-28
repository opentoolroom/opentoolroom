# CAD reading (optional)

Reads STEP and DXF files, takes extra facts from them, and compares them with the drawing. It is a separate install, because the CAD engine is large.

> **Status:** planned for [0.0.7](../../ROADMAP.md). There is no code here yet.

## What will be here

- STEP: outer size, volume, holes, thickness, bends
- DXF flat pattern: cut length and cut-outs
- Comparison with the sizes on the drawing

## Keep in mind

The drawing stays in charge of tolerances, threads, finish and notes. When the drawing and the model disagree, the engineer decides.

**Built with:** Python, OpenCascade, ezdxf<br>
**Licence:** [Apache-2.0](LICENSE)
