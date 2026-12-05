# LLM-Wikitila

**Fast, evidence-backed search + local knowledge graph for any project folder** — no vector store, no cloud, no model in the runtime path.

LLM-Wikitila makes a project folder (second brain, documentation folder, Markdown vault) searchable in seconds and returns **evidence-backed answers instead of mere hits**: file, heading, and the original passage, with authority, supersession, and freshness checks. Beyond Markdown and plain text, **standard Office file types are indexed directly** — Word, Excel, PowerPoint (`.docx`/`.xlsx`/`.pptx`), LibreOffice (`.odt`/`.ods`/`.odp`), CSV/TSV, and RTF (plus opt-in `.html`/`.htm`) with zero extra dependencies, and PDF with the optional `pypdf` package. On the write side, pure-stdlib gates verify links, verbatim blockquotes, numbers, and register conflicts (`lint`, `verify`, `preflight`, `triage`), while an enforced cloud boundary keeps `local_only` files on disk and masks outbound text before any opt-in `--allow-cloud` call. An optional local knowledge graph (Graphify + a small local model) adds navigation and cross-references — it is never the source of truth for answers.

> Deutsche Version: [README.de.md](README.de.md)

## Evidence-backed benefits (measured)

| Benefit | Measurement |
|---|---|
| Hit rate | **R@10 1.00** on a 50-question catalog; `graphify query` (graph RAG) reaches 0.25 |
| Speed | ~20 ms per search, deterministic, no service, no GPU |
| Evidence instead of claims | Original passage + quote instead of a graph summary |
| Validity instead of relevance | The authority register resolves which source is canonical and still current |
| Controlled "not supported" | Signals for missing knowledge instead of a plausible wrong answer |
| No vector store required | SQLite FTS5/BM25 suffices; embeddings are measurably unnecessary |
| No model in the runtime path | Decision models measurably worsened ranking and answer gating |

*Measured 2026-11-15 with LLM-Wikitila 0.1.0–0.2.0 on the owner’s private 50-question catalog; not reproducible from the repo. These values age with every change to corpus, catalog, and code — the current state of the tool chain is in the [CI](https://github.com/Agantila/LLM-Wikitila/actions), that of a vault comes from its own catalog ([docs/validation.en.md](docs/validation.en.md)).*

Details and measurement limits: [docs/benefits.en.md](docs/benefits.en.md) · [docs/validation.en.md](docs/validation.en.md)

## Quick start

```bash
# 1. Set up inside a project folder (idempotent)
./install.sh /path/to/project-folder          # or: python3 wikitila.py --root <folder> init (under Windows: wikitila.cmd)

# 2. Search (~20 ms; use --refresh to run an incremental build first)
python3 wikitila.py --root /path/to/project-folder search "What is the current price?" -k 5

# 3. Check coverage, freshness, and health
python3 wikitila.py --root /path/to/project-folder manifest
python3 wikitila.py --root /path/to/project-folder check      # exit 0 = current, exit 1 = drift
python3 wikitila.py --root /path/to/project-folder doctor     # health check: index, register, graph, scope, cloud endpoints

# 4. Verify the write side & human decision queue (pure stdlib)
python3 wikitila.py --root /path/to/project-folder preflight note.md  # single intake gate: lint + verify + FTS5/register conflicts
python3 wikitila.py --root /path/to/project-folder verify --all       # verify links, verbatim blockquotes, numbers/dates/versions
python3 wikitila.py --root /path/to/project-folder triage             # compact human queue: unconfirmed/stale register & findings
python3 wikitila.py --root /path/to/project-folder lint --all         # frontmatter convention check
```

Every answer carries `answer_status` (`belegt` · `widersprüchlich` · `belegt_gueltigkeit_unbestaetigt` · `nicht_belegt`), flags such as `kanonisch` / `überholt durch` / `veraltet`, the original passages (`passages`), plus a coverage grade (`term_coverage`/`uncovered`) and a `trace`.

The evidence is the passage the hit's `heading` and `snippet` belong to (`passages[0]` by default; with `passage_widen` it can sit further down, never as a `context: true` chunk). The optional graph only boosts existing text hits — it is no fallback and never evidence: on `nicht_belegt` agents rephrase with corpus words, try `rg`, and use `graphify explain`/`path` for candidate files only ([agentic setup](docs/agentic-setup.en.md)).

## Installation

For humans: [docs/installation.en.md](docs/installation.en.md) — prerequisites, step by step, troubleshooting.
For AI agents (fresh setup, Second-Brain transition, or version upgrades): [docs/agentic-setup.en.md](docs/agentic-setup.en.md) — universal bootstrap prompt, `wikitila.py inspect --json`, answer contract, and maintenance rules (German: [docs/agentic-setup.de.md](docs/agentic-setup.de.md)).

**Platform note:** The commands in this README use Linux/macOS notation (`python3`, `/path/…`). On Windows the interpreter is called `python` or `py -3` and paths read `C:/…`; `./install.sh` and `./wikitila` (Git Bash) select the interpreter themselves. Details: section [Windows](docs/installation.en.md#windows) in the installation guide.

## What's included

```
LLM-Wikitila/
├── wikitila.py                # Main tool: inspect · init · build · search · coverage · status · manifest · check · doctor · eval · lint · verify · triage · preflight · embed
├── wikitila_extract.py        # Office/HTML/PDF text extraction (OOXML, ODF, CSV/TSV, RTF, opt-in HTML pure stdlib; PDF optional via pypdf)
├── wikitila_verify.py         # Pure stdlib write-side evidence verification (verify), human decision queue (triage), and intake gate (preflight)
├── wikitila_graph.py          # Optional: Graphify extraction (Ollama or OpenAI-compatible with cloud guard & audit), stats, verify, --window, migrate-cache, --consolidate
├── validate_catalog.py        # Validation against a question catalog (5 levels, targets per vault, split, sweep)
├── test_wikitila.py           # Unit tests (synthetic corpus, no network/Ollama; loads extract & graph test suites)
├── install.sh, wikitila, wikitila.cmd  # installer (shell around `init`) and wrappers; select the interpreter themselves
├── pyproject.toml            # Python package (prepared, not published: pip install -e .)
├── tools/gates.sh             # Runs all six quality gates in one invocation
├── tools/bench.py            # Performance measurement on synthetic corpora (release checklist)
├── requirements-optional.txt  # Optional dependencies of the knowledge graph (pinned)
├── config.example.toml        # Example configuration (→ wikitila.toml)
├── authority_register.example.json  # Template for the authority register
├── golden_catalog.example.jsonl     # Template for the question catalog
├── AGENTS.md                  # Instructions for AI agents (development, gates, memory, PM)
├── CLAUDE.md                  # Pointer to AGENTS.md for Claude Code
├── CHANGELOG.md               # Version history
├── SECURITY.md                # Security model, masking, and cloud privacy boundary
├── examples/demo-corpus/      # Synthetic mini folder for the example catalog (CI validation)
├── pm/                        # Project management: status, backlog, roadmap, plans, ADRs, memory, sessions
├── .github/                   # CI (tests, static check, demo validation), Dependabot (Actions, pip), issue/PR templates
├── skills/llm-wikitila/       # Skill for AI agents (with reference)
├── diagrams/                  # Architecture overview (HTML, standalone SVG, 2× PNG) + legacy Excalidraw stack diagram
├── review/                    # Review meta-prompt (EN + DE) and review reports
└── docs/                      # Documentation (English + German)
```

## Architecture overview

![LLM-Wikitila v0.7.3 architecture — deterministic core, write verification gate, and cloud boundary](diagrams/architecture-overview.png)

Interactive HTML source: [diagrams/architecture-overview.html](diagrams/architecture-overview.html) · Vector export: [diagrams/architecture-overview.svg](diagrams/architecture-overview.svg). Component details: [docs/architecture.en.md](docs/architecture.en.md).

## Dependencies

| Component | Requirement | Required? |
|---|---|---|
| Python | **≥ 3.11** (standard library suffices for search, write verification `verify`/`triage`/`preflight`, and `.md`/`.txt`/OOXML/ODF/CSV/TSV/RTF/opt-in `.html`) | yes |
| SQLite with FTS5 | included in Python ≥ 3.11 | yes |
| `pypdf` (`pip install pypdf`, pinned in `requirements-optional.txt`) | only for `.pdf` text extraction (pure Python, BSD license) | optional |
| Ollama + `maternion/ling-3.0-tiny:8b` | only for the knowledge graph | optional |
| Graphify package (`python3 -m pip install -r requirements-optional.txt`, pinned: `graphifyy==0.4.16`, `networkx==3.6.1`) | only for the knowledge graph | optional |
| `embeddinggemma:latest` (Ollama) + `numpy` | only for optional embeddings | optional |

No Docker, no vector-store service, no cloud by default. Any remote endpoint requires explicit opt-in (`--allow-cloud` or `[privacy] allow_cloud_endpoints`), enforces output masking before sending, respects `[privacy] local_only` / `cloud: deny`, and logs metadata to `graphify-out/wikitila_cloud_audit.jsonl`. The search index is a single SQLite file inside the target folder (`.wikitila/index.db`, mode `0600`).

## Documentation

| Topic | Deutsch | English |
|---|---|---|
| Installation | [docs/installation.de.md](docs/installation.de.md) | [docs/installation.en.md](docs/installation.en.md) |
| Architecture | [docs/architecture.de.md](docs/architecture.de.md) | [docs/architecture.en.md](docs/architecture.en.md) |
| Authority register | [docs/authority-register.de.md](docs/authority-register.de.md) | [docs/authority-register.en.md](docs/authority-register.en.md) |
| Operations | [docs/operations.de.md](docs/operations.de.md) | [docs/operations.en.md](docs/operations.en.md) |
| Validation | [docs/validation.de.md](docs/validation.de.md) | [docs/validation.en.md](docs/validation.en.md) |
| Evidence-backed benefits | [docs/benefits.de.md](docs/benefits.de.md) | [docs/benefits.en.md](docs/benefits.en.md) |
| Agentic setup | [docs/agentic-setup.de.md](docs/agentic-setup.de.md) | [docs/agentic-setup.en.md](docs/agentic-setup.en.md) |

## License

[MIT](LICENSE) — open and commercially usable. Developed by AGANTILA as an LLM-wiki extension with Graphify and a measured evidence contract.
