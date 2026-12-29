# Core reader

Reads a drawing and returns checked values. It opens the file, reads PDF text, asks an AI model only for pictures, parses each callout, then checks and scores it.

> **Status:** planned for [0.0.1](../../ROADMAP.md). There is no code here yet.

## What will be here

- PDF text reader and callout parser
- ISO 286, ISO 2768, thread and datum checks
- A list of every text area that was not read
- Confidence score and flags
- AI model connectors: OpenAI-style and Anthropic (0.0.2)

## Keep in mind

AGPL packages must not be added here, because they would stop this folder from being Apache-2.0. That rules out PyMuPDF and Ultralytics YOLO here. They may be used only in a [separate comparison](../../docs/technology.md#used-only-for-comparison).

**Built with:** Python, pdfplumber, pypdfium2, Pydantic<br>
**Licence:** [Apache-2.0](LICENSE)
