# Core reader

Reads a CAD PDF and returns every callout with its fields, its place and its doubts. It works alone, without the app. The [part packs](https://github.com/opentoolroom/opentoolroom/tree/main/packs) add the engineering checks.

> **Status:** part of version [0.0.1](https://github.com/opentoolroom/opentoolroom/blob/main/ROADMAP.md). It reads a CAD PDF into a `DrawingDoc` record and an Excel sheet.

```bash
pip install opentoolroom-core opentoolroom-packs
python -m opentoolroom_core read bracket.pdf
```

```python
from opentoolroom_core import read_drawing

drawing = read_drawing("bracket.pdf")
for callout in drawing.callouts:
    print(callout.text, callout.flags)
for place in drawing.not_read:
    print(place.page, place.box, place.reason)
```

- Numbers are text, exactly as printed. A field that is not printed is `None`.
- A file that cannot be read raises `CannotRead`, with the reason in plain words.
- `drawing.record` holds everything as in the JSON file, in the [`DrawingDoc`](https://github.com/opentoolroom/opentoolroom/blob/main/specs/drawing-doc.schema.json) format.
- For the same checks as in the app, install `opentoolroom-packs` too:

```python
from opentoolroom_core import read_drawing
from opentoolroom_packs import check_drawing

drawing = read_drawing("bracket.pdf", check=check_drawing)
```

## What is here

| Module | Job |
| :-- | :-- |
| `open_file.py`, `reader_process.py`, `memory.py` | Opens a PDF in a separate process, with limits on size, pages, time and memory |
| `characters.py`, `shapes.py` | Every character, line and curve with its place on the page |
| `signs.py` | Signs drawn as lines, such as Ø, ±, °, ∥ and ⌖ |
| `coverage.py` | The last look: text that ended nowhere is shown as not read |
| `outlines.py` | Finds text that was saved as shapes, so that it is reported and not missed |
| `cells.py`, `group.py` | Characters into callouts, with their tolerances, frames and second lines |
| `areas.py` | Border, title block and tables, whose numbers are not sizes |
| `support.py` | Dimension lines, surface finish signs and item numbers around a text |
| `parse.py` | The text of a callout into fields. What does not fit completely is not read |
| `page.py`, `document.py` | Every text ends as a value, a note, left out with a reason, or not read |
| `drawing.py` | `read_drawing`, the call for use from Python |
| `excel.py` | The workbook: values, not read, title block and notes, about this file |
| `command.py`, `__main__.py` | The `read` command, shared with the app |

## What will be here

- Confidence score (0.0.2)
- AI model connectors: OpenAI-style and Anthropic (0.0.2)

## Keep in mind

AGPL packages must not be added here, because they would stop this folder from being Apache-2.0. That rules out PyMuPDF and Ultralytics YOLO here. They may be used only in a [separate comparison](https://github.com/opentoolroom/opentoolroom/blob/main/docs/technology.md#used-only-for-comparison).

**Built with:** Python, pypdfium2, openpyxl<br>
**Licence:** [Apache-2.0](https://github.com/opentoolroom/opentoolroom/blob/main/packages/core/LICENSE)
