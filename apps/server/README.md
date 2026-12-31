# OpenToolroom

Turns a mechanical drawing into a checked Excel sheet. It reads PDF files that a CAD program exported, on your own computer and without AI.

> **Status:** the `opentoolroom` command is part of version [0.0.1](https://github.com/opentoolroom/opentoolroom/blob/main/ROADMAP.md). It is tested on Linux only. The server for the app is planned for 0.0.3.

[How to install and try it](https://github.com/opentoolroom/opentoolroom/blob/main/README.md#try-it)

```text
$ opentoolroom read bracket.pdf
bracket.pdf, 1 page, A3, mm
  24 values read, 3 need a look, 1 place not read
  Saved bracket.xlsx and bracket.json
An engineer must check these values before use.
```

Results that are already there are not replaced, because someone may have corrected them. `--overwrite` replaces them. `opentoolroom read --help` shows every option and exit code.

## What will be here

The server behind the app. It will listen only on your own computer by default.

- HTTP API
- Job queue
- Database, stored files and history of edits

**Built with:** Python. Later FastAPI, SQLAlchemy, Alembic, SQLite or PostgreSQL<br>
**Licence:** [AGPL-3.0](https://github.com/opentoolroom/opentoolroom/blob/main/LICENSE)
