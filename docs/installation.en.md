# Installation (English)

## Prerequisites

| Component | Requirement | Needed for |
|---|---|---|
| Python | ≥ 3.11 (standard library) | Search, write verification (`verify`/`triage`/`preflight`), and `.md`/`.txt`/OOXML/ODF/CSV/TSV/RTF/opt-in `.html` — always |
| SQLite FTS5 | included in Python ≥ 3.11 | Search — always |
| `pypdf` | `python3 -m pip install pypdf` (or `pip install -e ".[pdf]"`, pinned in `requirements-optional.txt`) | `.pdf` text extraction (optional, pure Python, BSD license) |
| Ollama | installed and running | Knowledge graph (optional) |
| `maternion/ling-3.0-tiny:8b` | `ollama pull maternion/ling-3.0-tiny:8b` | Knowledge graph (optional) |
| Graphify + networkx | `python3 -m pip install -r requirements-optional.txt` (pinned: `graphifyy==0.4.16`, `networkx==3.6.1`; PyPI name **graphifyy**, import `graphify`) | Knowledge graph (optional) |
| `embeddinggemma:latest` + `numpy` | only for embeddings | Embedding (optional, off by default) |
| Python package (optional) | `python3 -m pip install -e .` in the clone; prepared, not published on PyPI | console entry points `llm-wikitila`, `llm-wikitila-graph`, `llm-wikitila-validate` |

Search itself needs only Python ≥ 3.11. Everything in `requirements-optional.txt` serves the knowledge graph alone (`wikitila_graph.py`); the versions are pinned, Dependabot proposes updates.

## Step by step

**Step 1 — Provide the repo.** Clone/copy this directory. The target folder (project/second-brain folder) stays untouched — LLM-Wikitila only adds `.wikitila/` (index) and `wikitila.toml` inside it. Anyone who wants the console entry points `llm-wikitila`, `llm-wikitila-graph` and `llm-wikitila-validate` installs the package in the clone (`python3 -m pip install -e .`, without dependencies; it is prepared and not published on PyPI).

**Step 2 — Set up (one command):**

```bash
./install.sh /path/to/project-folder
```

The installer is idempotent: it selects an interpreter (`PYTHON` → `python3` → `python` → `py -3`, each verified by a real call for Python ≥ 3.11 with sqlite3/FTS5 — `command -v` alone is not enough, see [Windows](#windows)), creates `wikitila.toml` and an **empty** `authority_register.json` if missing (entry layout: `authority_register.example.json`), builds the index, runs the index/source consistency check, and names the chosen interpreter at the end (`Interpreter: python3 (/usr/bin/python3)`).

Another interpreter: `PYTHON=/usr/bin/python3 ./install.sh …` or `PYTHON="py -3" ./install.sh …` (also applies to the `./wikitila` wrapper). If the named interpreter does not qualify (not found, older than 3.11, no sqlite3/FTS5), the script exits with 1 and names the reason — it does not silently fall back to another interpreter. Without `PYTHON` it checks `python3`, `python` and `py -3` and, on failure, names every checked candidate with its reason.

`init` is the command behind it and suffices on its own: `python3 wikitila.py --root /path/to/project-folder init` (under Windows `py -3 wikitila.py … init` or `wikitila.cmd --root … init`). Since 0.5.0 `install.sh` is only the shell that selects the interpreter. `init` is idempotent, creates a missing target folder and exits 0 even if drift remains right after the build (concurrent writer) — it says so then.

**Step 3 — Define exclusions.** Create `.graphifyignore` in the target folder (gitignore-like patterns, e.g. `Archive/`, `*Template_*.md`; comments: whole lines starting with `#` and inline comments after ` #` — a `#` without preceding whitespace stays part of the pattern). The same file applies to search and graph.

**Step 4 — Test the search:**

```bash
python3 wikitila.py --root /path/to/project-folder search "Your question" -k 5
```

**Step 5 — Fill the authority register.** Populate `authority_register.json` in the target folder with the canonical source for each recurring topic (guide: `docs/authority-register.en.md`). Only then do `kanonisch` / `überholt durch` / `veraltet` flags take effect.

**Step 6 — Optional: build the knowledge graph.** Only after steps 1–5; search works without the graph.

```bash
python3 wikitila_graph.py run --model maternion/ling-3.0-tiny:8b --workers 2
python3 wikitila_graph.py build
python3 wikitila.py --root /path/to/project-folder build
```

Note: The first graph run takes time (~0.3 documents per second, e.g. 1,250 documents ≈ 68 minutes) and is resumable (per-file cache). Without Ollama, an OpenAI-compatible backend works too (`--backend openai --url …`, only with `--allow-cloud`); options, privacy and retries: [Operations](operations.en.md#knowledge-graph-backend-and-run). `run` exits with **1** if documents failed and prints the first cause on the console (`FERTIG n ok, m fehlgeschlagen, … — erste Ursache: … — Details in graphify-out/wikitila_run.log`); another `run` resumes and takes only files without cache. `.md`/`.txt` that Graphify classifies as `paper` is extracted too. `wikitila_graph.py build` reports its counts: `Dokumente: N erkannt (davon K als paper geführt), X im Cache, Y ohne Cache; Z Dokument-Knoten angelegt`. The graph is **navigation**, not an evidence source.

**Graph cache after an upgrade: `migrate-cache`.** Up to 0.4.1 the graph wrote backslash paths under Windows, and the entity nodes carried the type `concept`; both no longer match the index (entity mappings stay low) and Graphify warns on every build (`… has invalid file_type 'concept' …`). `source_file` is now always POSIX-relative in the graph, entity nodes carry `file_type: rationale`. The subcommand reports and changes nothing:

```bash
python3 wikitila_graph.py migrate-cache [--root DIR]    # reports old caches (backslash paths, concept nodes)
python3 wikitila_graph.py migrate-cache --write          # rewrites them
python3 wikitila_graph.py build                          # then rebuild the graph …
python3 wikitila.py --root . build                       # … and the index
```

The cache key contains the platform's own path form: after a change of operating system (e.g. Linux → Windows), `run` extracts again.

## Windows

Under Windows 11, `python3` is often just the Microsoft Store alias: `python3` is found but only prints "Python was not found" and starts no Python. `install.sh` and the `./wikitila` wrapper therefore select the interpreter themselves — `PYTHON` → `python3` → `python` → `py -3`, each candidate verified by a real call (`install.sh`: version ≥ 3.11 and sqlite3 with FTS5; wrapper: version only, so it stays fast). The closing text of `install.sh` names the chosen interpreter. If none qualifies, both exit with 1 and a message with the next steps.

**Route 1 — Git Bash (Git for Windows).** The same commands as on Linux/macOS; paths in the form `C:/…`:

```bash
./install.sh "C:/path/to/project-folder"
./wikitila --root "C:/path/to/project-folder" search "Your question" -k 5
```

**Route 2 — native Python (cmd or PowerShell).** Python from python.org brings `python` and the launcher `py`. `install.sh` (Bash) is not needed; every command in this documentation works with `python` or `py -3` instead of `python3` and `--root C:/…`. To set up: `py -3 wikitila.py --root "C:/path/to/project-folder" init`.

**Route 3 — `wikitila.cmd`.** For cmd and PowerShell without Bash: `wikitila.cmd --root "C:/path/to/project-folder" status` selects `py -3`, then `python`; `PYTHON` overrides (may contain arguments, e.g. `PYTHON="py -3"`).

```bat
python wikitila.py --root "C:/path/to/project-folder" build
python wikitila.py --root "C:/path/to/project-folder" search "Your question" -k 5
```

**`uv` as an alternative.** Anyone who does not want to or cannot provide Python through an installer gets it via [`uv`](https://docs.astral.sh/uv/):

```bash
uv python install 3.14
uv run --no-project --python 3.14 python wikitila.py --root "C:/path/to/project-folder" build
```

The interpreter provided this way can be passed to `install.sh` and the wrapper with `PYTHON=` (`uv python find 3.14` prints the path).

**Long paths.** Without countermeasures Windows limits paths to 260 characters; deep folder trees then fail as early as checkout or on read. Keep the tool clone short (e.g. `C:\tools\wikitila`) and enable long paths for deep vaults: in Windows via the registry (`HKLM\SYSTEM\CurrentControlSet\Control\FileSystem`, `LongPathsEnabled = 1`) or the policy "Enable Win32 long paths", in Git with `git config --system core.longpaths true`.

**Line endings.** The repo fixes line endings to LF via `.gitattributes`, also on checkout under Windows (`core.autocrlf`). `install.sh` and `./wikitila` therefore run directly under Git Bash.

**Output.** The commands always write UTF-8, also in pipes and redirected files. In pipes Python otherwise used the system's code page, and characters such as `→` or `≥` made the call abort. If you process the output in Windows PowerShell (5.1), set `[Console]::OutputEncoding = [Text.Encoding]::UTF8` first so the bytes are read as UTF-8.

**Cloud placeholders.** OneDrive ("Files On-Demand") and Google Drive in streaming mode keep files without local content as placeholders; the first `build` downloads the entire stock while indexing. Make the folder fully available locally first or plan for it, and exclude `.wikitila/` from synchronization (see [Operations](operations.en.md#cloud-drives-and-network-folders)).

## Verification

```bash
python3 wikitila.py --root . status             # Index state
python3 wikitila.py --root . manifest           # Coverage report (scope, exclusions)
python3 wikitila.py --root . check              # Index/source consistency (exit 1 on drift)
python3 wikitila.py --root . doctor             # Health check: index, register, graph, scope, cloud endpoints (exit 1 on findings)
python3 wikitila.py --root . verify --all       # Verify links, verbatim quotes, and numbers against originals
python3 wikitila.py --root . triage             # Open human decision queue (unconfirmed/stale register & verify findings)
python3 wikitila.py --root . coverage "question"  # Answer coverage up-front (coverage grade)
bash tools/gates.sh                             # All six quality gates (unit tests, ruff, demo build/catalog/lint, LC_ALL=C)
```

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `check` exits 1 | index and source state diverge (since 0.5.0; before, `check` reported drift in the text only) | `build`, then repeat `check`; lists with `check --json` |
| `FEHLER: … liegt nicht auf diesem Rechner … --allow-cloud` (wikitila_graph.py) | cloud backend without approval | approve only if the head of every document may leave the machine (see Operations) |
| After upgrading to 0.5.0 files are missing from the index | they lie in a hidden folder (outside the scope since 0.5.0) | intended? otherwise `[corpus] include_hidden` or create the folder visibly |
| `python3` only prints "Python was not found" (Windows) | `python3` is the Microsoft Store alias, not Python | use `python` or `py -3`; `install.sh` and `./wikitila` select it themselves (section [Windows](#windows)); Python from python.org or via `uv` |
| `FEHLER: kein geeigneter Python-Interpreter gefunden …` (`install.sh`, `./wikitila`) | none of the candidates qualifies (version < 3.11, no sqlite3/FTS5, only the Store stub) | the message names every checked candidate with its reason; set `PYTHON=/path/to/python3.11+` |
| `no such module: fts5` | Python without FTS5 | another Python ≥ 3.11, e.g. `PYTHON=/usr/bin/python3` |
| `build` finds 0 files | Wrong `--root` or `.graphifyignore` excludes everything | Check path and ignore file |
| Hits from deleted files | Stale index | Run `build` |
| Graph run exits with 1 (`FERTIG n ok, m fehlgeschlagen, … — erste Ursache: …`) | Documents failed (Ollama stopped, model missing, no valid JSON answer) | read the first cause, `ollama list`, run `run` again (resumes); details in `graphify-out/wikitila_run.log` |
| Entity mappings are 0 | `graph.json` not rebuilt | Run `wikitila_graph.py build`, then `wikitila.py build` |
| Entity mappings stay low, Graphify warns `… has invalid file_type 'concept' …` | old graph cache (backslash paths, `concept` nodes) | `python3 wikitila_graph.py migrate-cache --write`, then `wikitila_graph.py build` and `wikitila.py build` |
| `FEHLER: Kein Index …` / `Index ist leer` (exit code 2) | `build` not run yet or empty scope | run `build`, check `include_ext`/ignore patterns |
| `FEHLER: Konfiguration fehlerhaft` | `wikitila.toml` is not valid TOML | fix line/column from the message |
| `Hinweis: Authority-Register …` | register unreadable or entry invalid | check JSON and field types (see docs/authority-register.en.md) |

More cases (locked index, unreadable files, graph hints in `status`, empty question): [error catalog in Operations](operations.en.md#error-catalog).
