# Technology

> These are the choices for version 0.1 and the path after it. Everything needed for version 0.1 is free. Some later company features, such as single sign-on, [may be paid](../LICENSING.md#what-stays-free-and-what-may-be-paid). The code arrives release by release, as listed in the [roadmap](../ROADMAP.md). Versions and licences were checked in December 2026.

## How choices are made

1. **Easy to install comes first.** A shop with one Windows PC must be able to run it without help.
2. **Few moving parts.** A new server or service is added only when the current one cannot do the job.
3. **Licences are checked.** Nothing under AGPL goes into the Apache-2.0 folders.
4. **Every choice can be swapped.** Database, file storage, queue and AI model each sit behind a small interface.

## Three ways to run it

The same code runs in all three. One PC comes first, the office server follows, and the enterprise setup is added when it is needed.

| | One PC | Office server | Enterprise |
| :-- | :-- | :-- | :-- |
| Install | One command, no Docker. A Windows installer later | Docker Compose | The same images with a Helm chart on Kubernetes |
| Database | SQLite | PostgreSQL | Managed PostgreSQL |
| Files | A folder | A folder with backup | S3-type storage |
| Workers | Inside the app | 1 to 4 containers | As many as needed |
| Local AI | Ollama | Ollama or vLLM | vLLM on GPU servers |
| Login | None, this PC only | Accounts | Company single sign-on |

Docker is not required on a shop PC. On Windows it needs virtualization turned on in the BIOS, and larger companies need a paid plan for Docker Desktop.

A local AI model always runs beside the app and not inside its container, because containers on a Mac cannot use the GPU.

## What it is built with

| Area | Choice | Reason |
| :-- | :-- | :-- |
| Language | Python 3.14. Versions 3.12 and 3.13 also work | The CAD engine has no build for 3.15 yet |
| Reading PDFs | pypdfium2 | Permissive licences, so the core can stay Apache-2.0. It gives text, angles and lines, so no second library is needed |
| Data formats | JSON Schema. Pydantic when the API comes | One definition for the code and for [`specs`](../specs) |
| AI models | Two small connectors, on httpx | Few packages to trust in an app that holds customer drawings |
| API | FastAPI | Describes its own API, which the dashboard and other tools can use |
| Database | SQLAlchemy, Alembic, SQLite, PostgreSQL 18 | One set of code for a single PC and a server |
| Job queue | A table in the same database | No extra server to install or watch |
| Dashboard | React, TypeScript, Vite | Well known, so contributors can join easily |
| Drawing view | PDF.js | Draws the sheet in the browser, with a box over each value |
| Excel and PDF files | openpyxl, ReportLab, pypdf | Work the same on Windows, macOS and Linux |
| STEP and DXF, optional | OpenCascade through cadquery-ocp, ezdxf | A separate install, because the CAD engine is large |
| 3D viewer, later | three.js | The server converts the STEP file, so the browser stays light |
| HTTPS on a server | Caddy | Gets and renews certificates by itself |
| Quality | uv, Ruff, mypy, pytest, Playwright, GitHub Actions | Quick checks on every change |

**In use today:** pypdfium2 and openpyxl. For development also uv, Ruff, mypy, pytest, jsonschema, Pillow, ReportLab and GitHub Actions. `scripts/check_licences.py` looks at the licence of every package that users install.

### Left out on purpose

| Not used | Reason |
| :-- | :-- |
| PyMuPDF, Ultralytics YOLO | AGPL or paid, which would stop the core from being Apache-2.0. Allowed [only for comparison](#used-only-for-comparison) |
| LiteLLM | Two small connectors cover the same models with less code to trust |
| Redis, Celery | The database can hold the queue at this volume |
| MinIO | Its open-source repository was archived in 2026 |
| ingress-nginx | Retired in 2026. The Helm chart will use Gateway API |

### Used only for comparison

PyMuPDF and Ultralytics YOLO may be used to check how good our own reader is. This is planned and not built yet. YOLO is an AI tool, so it is not compared before 0.0.2.

> [!WARNING]
> Both are offered under AGPL-3.0 or a paid commercial licence from their makers. They are not part of OpenToolroom and are not installed with it. Anyone who installs them must follow their licence. This is general information, not legal advice.

- The comparison gets its own folder under AGPL-3.0, with its own list of packages.
- The app, the core and the packs never import them and work fully without them.
- Each tool writes its result to a file, and the same scoring script scores every file.
- A model trained with Ultralytics YOLO is used only for comparison. It is not shipped, unless a commercial licence from Ultralytics covers it.

## How it grows

1. **The app keeps nothing in memory that matters.** Jobs, values and files live in the database and file storage, so more copies can run side by side.
2. **Workers are added when the queue grows.** Each one takes the next sheet from the job table. At the target of 60 seconds a sheet, one worker reads about 480 sheets in 8 hours.
3. **A shared GPU moves from Ollama to vLLM.** Both answer the same type of API, so only the address and model name change.

With a local model, the GPU is usually the limit and not the app.

## Built in from the first server release

These come with 0.0.3, because they are hard to add later:

- Settings through environment variables
- Database changes only through migrations
- A history of every edit, and approved copies that never change
- An owner on every job
- A health check address
- Containers that do not run as root
- Tests on both SQLite and PostgreSQL

## Added when needed

- Accounts and basic roles (0.2)
- Single sign-on through OpenID Connect (0.5)
- Helm chart and an offline install bundle
- Signed images with a list of everything inside them (SBOM)
- Monitoring through OpenTelemetry
- Tested backup and restore

## Changing a choice

Open an [issue](https://github.com/opentoolroom/opentoolroom/issues/new/choose) that says what does not work today, what you suggest, its licence, and what it adds to the install.
