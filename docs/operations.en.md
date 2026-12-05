# Operations and Maintenance (English)

## Rhythm

| When | What | Duration |
|---|---|---|
| after each work session with new/changed files | `python3 wikitila.py --root <folder> build` (incremental) | seconds |
| before reliable answers / in hooks | `python3 wikitila.py --root <folder> check` — detect drift (exit 1 on drift) | under 1 minute |
| after work sessions with new files | `python3 wikitila.py --root <folder> lint --all` — write side: frontmatter convention (fix violations, notes optional) | seconds |
| monthly | `python3 wikitila.py --root <folder> manifest` (coverage and exclusions) and `doctor` (health check) | under 1 minute |
| after larger changes or weekly | Graph: `wikitila_graph.py run` (changed files only; exits 1 if documents failed), then `build`, then `wikitila.py build` | minutes |

On Windows the interpreter is called `python` or `py -3` instead of `python3` (see [Installation](installation.en.md#windows)); `./install.sh` and the `./wikitila` wrapper select it themselves, `wikitila.cmd` is the entry point for cmd and PowerShell.

**After upgrading LLM-Wikitila**, the first `build` rebuilds the index once from scratch if the index format changed (message `Indexformat … → …: Vollneubau`, ADR-006). `status`, `check` and `doctor` report an outdated format beforehand. A graph cache from a version before the switch to POSIX paths and `rationale` nodes is reported by `wikitila_graph.py migrate-cache` and rewritten with `--write` (see [Installation](installation.en.md)). If you use embeddings, run `embed` again afterwards. After moving to 0.5.0, also check the number “removed” in the first `build` report: hidden folders are outside the scope by default since then (see below).

**After moving to 0.7.0**, the first `build` also rebuilds in full (index format 4 → 5: nothing is dropped when chunking any more). Three things to know: (1) The register alias rule is a word match (ADR-014) — an entry that was only matched through `note` or a substring of `scope` no longer lifts its canonical file; to compare with the old behaviour set `[authority] alias_match = "teilstring"`, and `doctor` says with `REGISTER_NOTE_OHNE_WIRKUNG` which words from `note` used to take effect (see the [authority register](authority-register.en.md)). (2) `init` now also adds `graphify-out/` to the `.gitignore` — run `init` once on an existing folder or add the line by hand. (3) `check --json` and `status --json` carry the new key `options_changed` (empty as long as the index options match the last build).

**Exit codes:** 0 = ok · 1 = check criterion violated: `check` found drift (new, changed, removed, outdated format, changed index options or unreadable), `lint` found violations, `doctor` found an issue, `validate_catalog.py --gate` failed, `wikitila_graph.py run` has failed documents · 2 = usage, configuration, or environment error (message `FEHLER: …`, no traceback), e.g. missing index, a question without search terms, or a cloud backend without `--allow-cloud`; the same in `wikitila_graph.py` (Graphify missing, service unreachable, folder not found) · 130 = interrupted (Ctrl-C).

**Change in 0.5.0:** `check` used to stay at exit 0 on drift and report it in the text only. Any caller that only knows the exit code took a drifting index for healthy. Since 0.5.0 it exits 1 (ADR-007). To only report, append `|| true` or evaluate `check --json`.

## Operations loop (automation)

No service, no autostart needed. A loop of `build` and `check` suffices; the graph run does not belong in a hook (GPU, long runtime). `init` and `build` wait up to 30 s for a locked index file.

```bash
# cron, systemd timer, git hook: build, then check. Exit 0 = current, 1 = drift remains (concurrent writer?).
python3 wikitila.py --root <folder> build && python3 wikitila.py --root <folder> check
```

```powershell
# Windows task (Task Scheduler): build, then evaluate the drift through the exit code
py -3 wikitila.py --root "C:/path/to/folder" build; py -3 wikitila.py --root "C:/path/to/folder" check
if ($LASTEXITCODE -eq 1) { Write-Warning "Index and source state diverge: build again" }
```

If drift remains after your own `build`, another session is writing right now: repeat `check` once before the finding counts (see [Concurrent writers](#concurrent-writers)). A vault with two levels (wiki and archive) needs no refresh script of its own: call the loop per level; a missing level is simply skipped by the caller.

## How agents use it

1. `python3 wikitila.py --root <folder> search "<question>" -k 5 --json` returns file, heading, passages, and reason.
2. Open only the named files — the original passage is the quote.
3. Connections: `graphify path "A" "B"` and `graphify explain "X"` on `graphify-out/graph.json` (only if the graph was built). Inside `search` the graph only expands existing text hits — it is no fallback. On `nicht_belegt`: rephrase (`unmatched_terms`, `coverage`) → `rg -i` → `graphify explain`/`path` for candidate files → abstain; a graph result is never the evidence, the passage in the opened file is.
4. Read the flags: `überholt durch …` → read the newer file; `kanonisch` → authoritative source; `veraltet`/`Gültigkeit nicht bestätigt` → factual validity open.
5. Read `Antwortstatus`: `nicht_belegt` → no reliable answer; `widersprüchlich` → multiple values with resolution; `belegt_gueltigkeit_unbestaetigt` → evidence present, validity open. The notes `Begriffe ohne Treffer …`, `Begriffe nicht im Top-1-Ergebnis …`, and `Begriffe ohne ko-lokalen Beleg …` (`term_coverage`/`uncovered`) show where the agent must abstain itself. Before the actual search, `wikitila.py coverage "question"` checks coverage cheaply.
6. Read `warnings`: the warning `N Datei(en)/Ordner beim letzten Build nicht lesbar — letzter Indexstand` means part of the index is of unknown freshness (see [Unreadable files](#unreadable-files)).
7. In doubt, run `doctor`: in one pass it says whether index, register, graph and scope are in order, and names the next step for every finding.
8. List questions ("which X exist?", "how many Y?") often top a navigation or index page — that is correct: its links are the evidence; the answer lives in the linked pages. A navigation page holds links, not content; `term_coverage` is structurally unreachable for it and not a ranking error.

## Conflict and freshness resolution

**Freshness:** time-dependent facts (prices, legal status, figures) get `stale_after` + `verified_at` in the register. Exceeded → answer status „belegt, aktuelle Gültigkeit nicht bestätigt“. A fresh index only proves that current files were read — never the factual validity.

**Conflict:** show both values with source, date and authority; resolve through the register (`supersedes`/`superseded_by` + `authority_confirmed` by the owner). Contradictions are never resolved silently by majority, graph or model.

**Make resolved supersession visible.** `widersprüchlich` means “several values found, resolution visible” — not “the sources contradict each other unexplained”. The status also applies when a superseded file is in the results; that is not an acceptance error. Search shows the resolution in two fields:

| Field | Meaning |
|---|---|
| `superseded_in_results` | Paths of the superseded files that are in the results |
| `resolved_by_authority` | `true` if **every** superseded file also has its successor in the results |

In the text there is a line `Auflösung: <old> → <new> (Nachfolgerin im Ergebnis)` or `(Nachfolgerin nicht im Ergebnis)`. With `resolved_by_authority: true` the agent names both values with sources and the successor as the current state. With `false` the successor is missing from the results: search for it specifically (path from `superseded_by` or the register) or leave the statement open.

**Answer gate rule (opt-in, ADR-008).** Search joins the terms of a question with OR; therefore almost every question has a hit, and the status is `belegt` as soon as there is one — even when the vault cannot answer the question. In a partner installation that was 10 out of 10 negative cases. With the rule, a question becomes `nicht_belegt` when a term is unknown to the index, long enough, and term coverage is too low:

```toml
[rank]
abstain_min_len = 7        # default 0 = off. A term unknown to the index from this length …
abstain_max_coverage = 0.5 # … together with term_coverage below this gives nicht_belegt.
```

The results stay visible; `trace.gate` names the term. The rule is off until it has been measured on your own vault: choose thresholds on the calibration part of the catalog (`validate_catalog.py --split`, then `--sweep-gate`) and confirm them on the holdout — no false abstention on positiv/authority. It catches questions with a foreign term, not near-the-topic ones („Safe Zones für Pinterest“: term unknown, coverage high). The agent remains responsible there, with `unmatched_terms`, `top1_missing_terms` and `term_coverage`.

## Operating scenarios

### Single-index operation with an on-demand bridge

A large source stock (archive, raw data, e.g. `raw/`) does not have to be indexed permanently. The pattern: **one** maintained index for the wiki; the archive stays untouched and is indexed only for the rare evidence search.

1. **Take the archive out of scope.** `.graphifyignore` in the folder gets a line like `raw/`. The same file applies to search and graph. Comments are allowed: whole lines starting with `#` and inline comments after ` #` (a `#` without preceding whitespace stays part of the pattern).
2. **Create the index outside the archive.** `WIKITILA_CONFIG` points to a config whose `[index] db` lies outside the archive. `build` creates only this file, `manifest` writes `source_manifest.json` next to it — the archive stays untouched.

```bash
# once: create a config outside the archive (any path, just not in the archive)
cat > /somewhere/outside/archive.toml <<'EOF'
[index]
db = "/somewhere/outside/archive-index/index.db"
EOF

# when needed: build and search the archive index
WIKITILA_CONFIG=/somewhere/outside/archive.toml python3 wikitila.py --root /path/to/archive build
WIKITILA_CONFIG=/somewhere/outside/archive.toml python3 wikitila.py --root /path/to/archive search "term" -k 5
```

Note: `WIKITILA_CONFIG` **replaces** the folder’s `wikitila.toml` completely, all other values come from the defaults. `.graphifyignore` and `authority_register.json` are still read from the folder. A relative `db` is relative to `--root`; `~` is not resolved — use an absolute path or `../…`.

3. **Refresh rarely.** Building a large archive for the first time takes minutes to hours and does not belong in a nightly cron with a tight time limit. Refresh archive indexes weekly or before a research, not daily.
4. **Inside the archive, ripgrep is the standard way.** For quick lookups `rg -i "term" raw/` is enough. The index pays off when passages with answer status and register resolution are needed (evidence search).

### Concurrent writers

`build` and `check` are **not atomic** against concurrent writers: If another session, a sync, or a hook writes a file between `build` and `check`, `check` reports drift although the index was just built. That is correct behaviour (the index lags behind), not an error. **Repeat drift directly after a build once** (`build`, then `check`) before the finding counts — in cron launchers do not rebuild or alarm on the first drift.

If another `build` is still running, the call waits up to 30 s for the index file and then reports it with its own note („ein anderer build läuft noch (30 s gewartet)“): wait until the other build ends, then try again.

### Cloud drives and network folders

- **Exclude `.wikitila/` from synchronisation** (OneDrive, Dropbox, Google Drive, Syncthing). The index changes on every build, is useless on other devices and contains full text — permanent sync for nothing.
- **Placeholders loaded on demand download the whole stock while indexing.** With OneDrive („Files On-Demand“) or Google Drive in streaming mode, files without local content are still files for `build`: the first build fetches them all — traffic and time for large folders. Either make the folder fully available locally first („Always keep on this device“) or plan for it. Offline placeholders fail to read and stay in the index with their last state (see below).
- **Network folders (SMB, NFS) build slowly**: every file is read and hashed. For continuous operation index a local folder or choose larger intervals.

## Changing index options

Four options determine what `build` produces from an **unchanged** file: `[index] max_chunk_chars`, `[index] min_chunk_chars`, `[corpus] max_extracted_chars` and `[index] frontmatter_fields`. Change one of them and the whole stock has to be created anew — the hash comparison alone does not notice it (ADR-015). Since 0.7.0 `build` stores these options in the index (`meta.processing`) and compares them on start:

| Command | Behaviour |
|---|---|
| `build` | `Index-Optionen geändert (index.max_chunk_chars: 450 → 120): Vollneubau` on stderr, then everything is new; the next build is incremental again |
| `check` | drift (exit 1), line `Index-Optionen geändert (…) — build baut den Index vollständig neu`; `--json`: `options_changed: ["index.max_chunk_chars"]` |
| `status` | `Hinweis: Index-Optionen weichen ab (index.max_chunk_chars: 450 → 120) — build baut ihn vollständig neu`; `--json`: `options_changed` |
| `doctor` | issue `INDEX_OPTIONEN` (exit 1); `doctor --fix` rebuilds |

Scope options (`include_ext`, `extra_ignore`, `include_hidden`, size limits) still heal themselves: a file that newly enters the scope has no hash entry; one that drops out is removed. If you change options only for a measurement (`WIKITILA_CONFIG` pointing at an own config with an own `[index] db`), you get two indexes that do not get in each other’s way.

**Making frontmatter fields searchable (opt-in, ADR-017 “proposed”).** `[index] frontmatter_fields = ["tags", "type"]` appends the values of these flat frontmatter lines to the searchable title field (BM25 weight 6, like `status` and `superseded_by`). Unknown keys are ignored; lists written as blocks (`tags:` with indented `- ` lines) stay outside. The default is empty; the measurement on your own catalog (`validate_catalog.py`, once with, once without) decides whether it stays.

## Retrieving numbers live

Stock and graph numbers (files, nodes, edges, communities) age with every run. They do not belong in documentation, `AGENTS.md` or session notes as fixed values — there the retrieval belongs:

| Question | Retrieval |
|---|---|
| How many files, sections, edges, vectors? | `python3 wikitila.py --root <folder> status`; `status --json` for the keys (`files`, `chunks`, `link_edges`, `entity_assignments`, `vectors`, `built`, `hints`, `graph`, `options_changed`) |
| What is in scope, what is excluded? | `python3 wikitila.py --root <folder> manifest --json` (the same object as `.wikitila/source_manifest.json`) |
| How large is the graph? | `python3 wikitila_graph.py --root <folder> stats` or `stats --json` (`present`, `nodes`, `links`, `communities`, `documents`, `entities`, `by_file_type`, `by_relation`); without `graph.json` it returns zeros and exit 0 |
| How did the last graph run go? | `graphify-out/GRAPH_REPORT.md` (summary line) and `graphify-out/wikitila_run_summary.json` (`ok`, `fehlgeschlagen`, `roh_gesichert`, `docs_pro_s`, `fehler`) |
| Do the graph’s entities agree with the documents? | `python3 wikitila_graph.py --root <folder> verify` (see [Knowledge graph](#knowledge-graph-backend-and-run)) |

## Hidden entries in scope

Files and folders whose name begins with a dot (`.trash/`, `.obsidian/`, `.venv/`, `.github/`) are **outside the index by default since 0.5.0** (ADR-011). Before, they were indexed: a deleted Obsidian note in `.trash/` kept appearing in search and answered as `belegt`. Graphify skips hidden entries anyway — index and graph mean the same stock since then.

- `[corpus] include_hidden = []` in `wikitila.toml` takes individual names back, e.g. `[".wikitila-parts"]`. The name must match exactly; a file inside an allowed folder needs its own entry if it is hidden itself. `.git` always stays out.
- Generated material (excerpts from PDFs, parts of long documents) belongs in a **visible** folder: only there is it in the graph too. An existing hidden folder can be indexed during a transition with `include_hidden`.
- `manifest` counts the excluded hidden entries as `excluded_hidden` (files by extension, folders as `(Ordner)`); explicitly ignored entries still count as `excluded_ignore`. `doctor` gives a note when hidden files with an indexable extension are in the folder.

## Unreadable files

If reading a file or folder fails during `build` — locked by a program, cloud placeholder offline, missing permissions — it does **not** disappear from the index: it keeps its last index state (ADR-012). Otherwise a read error would be indistinguishable from a deletion; that is why it is reported instead of guessed.

| Command | What appears |
|---|---|
| `build` | warning on stderr: `Warnung: N Einträge nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?) — letzter Indexstand bleibt im Index: …`; with `--json` the list of paths is in the key `unreadable` |
| `status` | `Hinweis: Beim letzten Build nicht lesbar (letzter Indexstand): …` |
| `check` | line `Nicht lesbar: N …`; counts as drift (exit 1) |
| `search` | warning `N Datei(en)/Ordner beim letzten Build nicht lesbar — letzter Indexstand` |
| `lint --all` | skips unreadable entries; in the text `, N nicht lesbar` (only when N > 0), in JSON the count in the key `unreadable` |
| `doctor` | `Hinweis: Beim letzten Build nicht lesbar …` (code `INDEX_UNLESBAR`) |

The affected part of the index is of unknown freshness: quote hits from it with care and verify against the original. **Fix:** unlock the file, make the placeholder available locally, or set permissions, then `build` — the entry is read again and the warning disappears. Only when the file is readable again or certainly missing does the next `build` clear the state.

**No last state after a full rebuild:** when a format change empties the whole index (ADR-006), there is nothing to keep. The entries are then missing from the index, the warning says `fehlen nach dem Vollneubau im Index`, and `search` gives no corresponding warning. The next `build` reads them again as soon as they are readable.

**Permanently unreadable:** a folder that never becomes readable (e.g. without permissions) keeps `check` reporting drift. If that is intended, add it to `.graphifyignore`.

## Setting up with `init`

`init` sets up a target folder and is idempotent — repeatable any number of times:

```bash
python3 wikitila.py --root <folder> init [--json]     # or: ./install.sh <folder> (selects the interpreter)
```

`init` creates `wikitila.toml` (from `config.example.toml`; if the template is missing, from the defaults) and an empty `authority_register.json`, adds `.wikitila/` and `graphify-out/` to the `.gitignore` of a Git repository (each exactly once; existing folders pick up the second entry with another run), builds the index, compares (`check`) and shows the status. If the target folder is missing, it is created — the only command that does so. If drift remains after its own build (concurrent writer), that is not a setup error: `init` exits 0 and says so. With `--json` it returns an object with `config_neu`, `register_neu`, `gitignore_neu`, `build`, `check`, `status`, `drift` and `hinweis`.

**Index file for the owner only.** It contains full text. `build` sets its mode to 0600 on POSIX systems (owner-readable only), new files silently, existing ones with a one-time note. Under Windows there is no file mode; the folder’s access control protects there.

## Health check with `doctor`

`doctor` checks in one pass whether everything fits together and names the next step for every finding:

```bash
python3 wikitila.py --root <folder> doctor [--deep] [--fix] [--lint] [--json]
```

- **Levels:** `BEFUND` means act (exit 1), `Hinweis` just know (exit 0).
- **`--deep`** adds `PRAGMA integrity_check` (slow on large indexes). **`--fix`** rebuilds a missing, outdated, damaged or differently configured index cleanly before checking again. **`--lint`** also checks the write side (reads the stock).
- **`--json`** returns `ok`, `python`, `sqlite` and `findings` with `level`, `code`, `message`, `hint` per finding (with `--fix` additionally `fix`). The `code` values are stable and meant for automation.

| Code | Level | Meaning | Next step |
|---|---|---|---|
| `ENV_KEIN_FTS5` | issue | this SQLite cannot do FTS5 | another Python, `PYTHON=` |
| `KONFIG_UNBEKANNT` | note | `wikitila.toml` contains unknown keys that are ignored | check spelling |
| `SCOPE_VERSTECKT` | note | hidden files lie outside the index | intended? otherwise `include_hidden` or a visible folder |
| `SCOPE_INCLUDE_HIDDEN` | note | `include_hidden` is active; Graphify does not know these folders | know it |
| `IGNORE_FEHLT` | note | no ignore file in the folder | define exclusions |
| `CLOUD_ORDNER` | note | folder lies in a cloud drive | exclude `.wikitila/` from synchronisation |
| `CLOUD_ENDPOINT_KONFIGURIERT` | note | `[embedding]` or `[decision]` points to an external host (ADR-019) | review approval (`allow_cloud_endpoints`) and `[privacy] local_only` |
| `PFAD_LAENGE` | note | (Windows only) folder path very long | enable long paths |
| `INDEX_FEHLT` | issue | no index | `build` or `doctor --fix` |
| `INDEX_LEER` | issue | index without files | `build`; check scope |
| `FORMAT_VERALTET` | issue | index format outdated | `build` |
| `INDEX_OPTIONEN` | issue | index options differ from the last build (ADR-015) | `build` or `doctor --fix` |
| `CHUNKS_INKONSISTENT` | issue | chunk mapping damaged | `doctor --fix` |
| `INDEX_BESCHAEDIGT` | issue | SQLite reports damage (with `--deep`) | `doctor --fix` |
| `INDEX_UNLESBAR` | note | unreadable entries from the last build | fix the cause, `build` |
| `INDEX_RECHTE` | note | index file readable by others (POSIX) | `build` sets 0600 |
| `REGISTER_PFAD_FEHLT` | note | register path without file in the index | correct the path in the register |
| `REGISTER_NOTE_OHNE_WIRKUNG` | note | `note` contains words that no longer act as aliases since 0.7.0 (ADR-014) | should one take effect: set `aliases` in the entry |
| `GRAPH_PFADE`, `GRAPH_SCOPE` | note | graph and index diverge | `migrate-cache`, `run`, align scope |
| `GRAPH_UNLESBAR` | issue | `graph.json` damaged | `wikitila_graph.py build` |
| `LINT_VERSTOSSE` | note | (only with `--lint`) files violate the write contract | `lint --all` |
| `OFFICE_PDF_EXTRA_FEHLT` | note | `.pdf` files in scope, `pypdf` not installed | `pip install pypdf` or remove `.pdf` from `include_ext` |
| `OFFICE_UNEXTRAHIERBAR` | note | Office/PDF files encrypted, damaged or without text (scan PDF) | remove password, repair or run OCR |
| `OFFICE_LEGACY_VORHANDEN` | note | legacy binary formats (`.doc`/`.xls`/`.ppt`) in folder | re-save as `.docx`/`.xlsx`/`.pptx` or `.odt`/`.ods`/`.odp` |

## Machine-readable output

With `--json`, stdout carries **only the JSON object**; warnings and hints still go to stderr (and, where mentioned, are also in the object). Never parse output by text search — use the keys. `TestJsonContract` holds the key sets.

| Command | Keys |
|---|---|
| `search --json` | `results` (per hit file, `heading`, `passages`, `score`, `why`), `answer_status`, `superseded_in_results`, `resolved_by_authority`, `unmatched_terms`, `top1_missing_terms`, `term_coverage`, `uncovered`, `uncovered_hint`, `trace`, `bm25_top`, `note`, `warnings`, `ms` |
| `build --json` | `format`, `version`, `full_rebuild` (true after a format-triggered full rebuild), `files`, `changed`, `removed` (list), `unreadable` (list), `unextractable` (list `[{path, reason}]`), `chunks`, `link_edges`, `entity_assignments`, `seconds` |
| `check --json` | `drift`, `index_exists`, `format_outdated`, `options_changed` (keys of the changed index options, since 0.7.0), `counts` (`scope`, `indexed`, `new_changed`, `removed`, `unreadable`), `new_changed`, `removed`, `unreadable`, `unextractable` (complete lists) |
| `status --json` | `version`, `index_format`, `format_current`, `built`, `files`, `chunks`, `link_edges`, `entity_assignments`, `vectors`, `hints` (list of hints, also printed as text), `graph` with `present`, `documents`, `entity_edges`, `resolved_entity_edges`, `only_index`, `only_graph` (with an unreadable `graph.json` the numbers are `null`), `options_changed` (since 0.7.0) |
| `manifest --json` | the manifest object, the same one `manifest` writes as `.wikitila/source_manifest.json`; `totals.excluded_hidden` since 0.5.0 |
| `init --json` | `ordner`, `config_neu`, `register_neu`, `gitignore_neu`, `build`, `check`, `status`, `drift`, `hinweis` |
| `doctor --json` | `ok`, `python`, `sqlite`, `findings` (per finding `level`, `code`, `message`, `hint`), with `--fix` additionally `fix` |
| `lint --all --json` | `checked`, `ok`, `notes`, `violations`, `excluded`, `unreadable`, `files` (per file `path`, `errors`, `notes`) |
| `lint <file> --json` | `path`, `errors`, `notes`; for excluded files additionally `excluded: true` |
| `verify --all --json` | `checked`, `ok`, `violations`, `notes`, `excluded`, `unreadable`, `counts` (`broken_link`, `quote_not_found`, `number_mismatch`), `files` |
| `verify <file> --json` | `path`, `violations`, `notes`, `counts`; for excluded files additionally `excluded: true` |
| `triage --json` | `total`, `by_category`, `items` (`category`, `severity`, `path`, `id`, `detail`, `action`) |
| `preflight <file> --json` | `path`, `status` (`ok`/`review`/`reject`), `lint`, `verify`, `similar_docs`, `authority_hits`, `potential_conflicts` |

## Evidence verification, human triage and intake gate (ADR-019)

- **`verify [file | --all] [--strict-numbers] [--json]`:** Deterministically checks Markdown documents without a model for (1) broken internal wikilinks and relative Markdown links (ignoring code blocks and external URLs), (2) blockquotes with a local source reference verbatim against the original (including Office/PDF via `wikitila_extract.py`, supporting `...`/`[...]`/`…` ellipses), and (3) numbers, dates and versions in quotes and introducing claim lines (`--strict-numbers` also checks DE/EN number words such as `fünf` vs. `five`/`5`). Exits 1 on violation. Three source-reference forms (ADR-021): `[[wikilink]]` and `[text](path)` are local evidence references and are always checked; a bare `Quelle:`/`Source:` token counts as local only when it is path-shaped (contains `/` or `\`, or ends with an extension from `include_ext`) — an unresolvable one stays a violation. Any other bare token that resolves to nothing (a database or manufacturer name like `DailyMed`, or a mid-sentence `Quelle:`) is an external reference and yields the hint `unattributed_quote`, never a violation. Quote comparison tolerates mixed quote characters (`„…"`, `"…“`).
- **`triage [--with-verify] [--json]`:** Aggregates only genuine open human decisions (expired `stale_after`, unconfirmed register entries `authority_confirmed != true`, frontmatter vs. register conflicts, missing `superseded_by` successors, `unreadable`/`unextractable`, optionally `verify` violations). Exits 1 when items exist, 0 when clean.
- **`preflight <file> [--strict-numbers] [--json]`:** Single deterministic intake gate before adopting a new or changed file: combines `lint` + `verify` + FTS5 similarity lookup (`similar_docs`) + authority conflict check (`authority_hits`, `potential_conflicts`). Status `"reject"` exits 1, `"review"` and `"ok"` exit 0.
- **Search freshness (`search --refresh`, `[index] warn_stale_hours`):** `search()` reports outdated `INDEX_FORMAT` and changed index options immediately in `warnings`; optional `[index] warn_stale_hours > 0` warns on old indexes. `search --refresh` runs an incremental `build` before searching (keeping stdout pure JSON with `--json`). Expired `stale_after` on top-1 reliably sets `answer_status` to `belegt_gueltigkeit_unbestaetigt`.
- **Unified cloud boundary:** Every external endpoint (`wikitila_graph.py`, `[embedding]`, `[decision]`) requires explicit approval (`--allow-cloud` / `[privacy] allow_cloud_endpoints = true`), masks content before sending (`ausgabe_maskierung`), skips `[privacy] local_only` files and frontmatter `cloud: deny` / `privacy: local`, and logs cloud graph transfers without document text to `graphify-out/wikitila_cloud_audit.jsonl`.
- **Provenance profile & HTML snapshots (opt-in):** Optional flat frontmatter fields (`source_url`, `source_sha256`, `captured_at`, `trust_tier`) support source provenance; locally saved web snapshots (`.html`/`.htm`) can be indexed opt-in via `[corpus] include_ext` using the stdlib `html.parser` extractor.

## Knowledge graph: backend and run

`wikitila_graph.py` speaks Ollama by default (local, `think: false`, JSON schema). Without a GPU or on a weak machine an OpenAI-compatible backend is worthwhile (ADR-009):

```bash
# Cloud only with approval: the head of every document goes to the provider.
python3 wikitila_graph.py run --backend openai --url https://api.provider.example/v1 --model model-name \\
    --extra-json '{"thinking": {"type": "disabled"}}' --allow-cloud --workers 4
python3 wikitila_graph.py run --dry-run --backend openai --url … --allow-cloud   # only the plan, no call
```

| Option | Meaning |
|---|---|
| `--backend ollama\|openai` | default `ollama`; `openai` calls `/chat/completions` with JSON mode |
| `--url` | service (default `OLLAMA_URL` or `http://localhost:11434`); required for `openai` |
| `--api-key-env` | name of the environment variable holding the key (default `WIKITILA_API_KEY`); the key itself never belongs on the command line |
| `--extra-json` | JSON object with further request fields, e.g. to switch off reasoning |
| `--allow-cloud` | explicitly confirms that document heads leave the machine |

- **Privacy guard:** a host outside localhost requires `--allow-cloud`, otherwise exit 2 — before any document leaves the machine. With a cloud backend Graphify’s strict rule for sensitive file names applies (token, secret, password, credential stay out). The content is not checked.
- **Reasoning models** spend the token budget on reasoning and then deliver no JSON. Switch it off with `--extra-json`. Observed in a partner installation: empty answers without the switch, 0 errors on 740 documents with `thinking: disabled` (one provider, one run). Since 0.7.0 the error message itself says when the token budget presumably went into reasoning (“leer; N completion_tokens, M Zeichen Reasoning — …”), and the raw answer is saved for diagnosis in `graphify-out/wikitila_fehlgeschlagen.jsonl` (see below).

| Provider kind | Field in `--extra-json` | Applies to |
|---|---|---|
| Qwen-/vLLM-style servers | `{"chat_template_kwargs": {"enable_thinking": false}}` | OpenAI-compatible servers other than Ollama with a Qwen template |
| Qwen3 on some servers | `{"enable_thinking": false}` | servers that accept the switch at the top level |
| OpenAI-compatible with reasoning levels | `{"reasoning_effort": "minimal"}` (or `"none"` where offered) | models with an adjustable reasoning depth |
| Anthropic-compatible proxies | `{"thinking": {"type": "disabled"}}` | proxies that pass the thinking block through |
| Ollama | `think: false` (set by the tool itself) | local, no `--extra-json` needed |

**Not verified:** This table comes from documentation knowledge, not from a run. The fields are provider-specific; strict APIs reject unknown fields with HTTP 400. Before a large run, check with `--limit 1` that the field is accepted and the answer contains JSON.

- **Robustness:** up to three attempts per document. Timeout, connection errors, HTTP 429 and 5xx with a wait (2 s, 8 s); invalid JSON repaired once with an instruction; other HTTP errors not repeated. The extraction is fitted to the schema (lists capped, entries without a name dropped) instead of failing entirely.
- **Proof:** `graphify-out/wikitila_run_summary.json` holds backend, model, counts, throughput and errors per document (`art`: `kein_json`, `http_429`, `timeout`, `verbindung` …); since 0.7.0 also `roh_gesichert`. `--dry-run` names documents, calls (without and with `--window`) and an estimated duration based on the last run.
- **Raw backup of failed answers.** When a document finally ends with `kein_json`, `run` appends a line to `graphify-out/wikitila_fehlgeschlagen.jsonl`: `path`, `versuch`, `modell`, `art`, `zaehl` (token counts), `reasoning_zeichen` (length of a reasoning part, if the answer carries one), `text_anfang` (at most 2,000 characters, for at most 50 answers per run), `zeit`. The file is written in the collector thread, not in the workers, and is continued from run to run — delete it when needed. Like the cache it belongs to the local folder and can contain document text (never commit it; `init` adds `graphify-out/` to the `.gitignore`).
- **Long documents window by window (`--window`, opt-in).** Without the switch `run` extracts only the head of a document (`MAX_CHARS` plus the headings of the rest) — a long report loses its rear part. With `--window` the complete text is split at blank lines into windows, one call per window (header line `Titel: … (Fenster i von n)`), and the results are merged into **one** cache entry (`summary` from the first window with text, entities deduplicated by name and type, relations by source, target and relation, with the same caps as a single call). If one window finally fails, the document fails without a half entry; the run can be resumed through the cache. Entries from windowing carry `"window": true`; with `--window`, older entries without the marker count as open and are extracted again — the first run with `--window` therefore repeats the whole stock. The behaviour of a real model across window boundaries is **not verified**: release it only after a trial run (`--limit` on a handful of long documents, then `verify`).
- **`stats` — figures without Graphify.** `python3 wikitila_graph.py --root <folder> stats [--json]` counts `graph.json`: nodes, links, communities, documents, entities, distributed by `file_type` and relation. Without `graph.json`: zeros and exit 0 (the graph is optional). Unreadable: message, exit 2.
- **`verify` — cache against the documents (reporting only, exit 0).** `python3 wikitila_graph.py --root <folder> verify [--json] [--verbose]` reads every cache entry and the **complete** source text, without a model and without Graphify. An entity is `supported` when every word of its name occurs in the text at a word boundary, otherwise `absent` (the model read it into the document). A relation between two entities is `supported` when both are present and one occurrence each lies at most 300 characters apart, `unsupported` when both are present but never close together, and `absent` when one is missing. The text names the counts and the ten most frequent `absent` names; `--json` returns `dokumente`, `unlesbar`, `entitaeten` (`supported`, `absent`), `relationen` (`supported`, `unsupported`, `absent`) and `absent_beispiele`; `--verbose` lists everything per document. A high `absent` share means: different model, larger windows, or the stock does not match the cache (old cache after a move — `migrate-cache`).

## Write side: generated files and workflow status

- **Never edit generated files by hand** (excerpts, parts, scaffolds from a generator). There are two ways: exclude them in `wikitila.toml` under `[lint] exclude` (patterns on file name or relative path, case-insensitive) or have the generator write a `description` so they fulfil the convention. A hidden generator folder (e.g. `.wikitila-parts/`) is outside the index since 0.5.0; if it should stay searchable, use `include_hidden` or — better, because then also in the graph — create it visibly.
- **`status_values` is configurable.** The default `draft`, `stable`, `deprecated`, `superseded` is a recommendation, not a law: workflow states of a project (open, running, parked, waiting-for-…) are legitimate — add them to `status_values`. A status outside the list is a note, not a violation, and does not affect the exit code. `superseded` is down-ranked by the index.
- **Goal:** `lint --all` without violations. Notes are allowed.

## Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `no such module: fts5` / `kein sqlite3-Modul` | Python without SQLite/FTS5 (e.g. self-built pyenv) | another Python ≥ 3.11, e.g. `PYTHON=/usr/bin/python3` |
| `check` exits 1 | index and source state diverge (since 0.5.0) | `build`, then repeat `check`; lists with `check --json` |
| `FEHLER: …` with exit 2 right at the start, the question is empty or stop words only | `search`/`coverage` without a search term | ask a question with at least one search term — a usage error is not an answer status |
| `FEHLER: … liegt nicht auf diesem Rechner … --allow-cloud` | cloud backend without approval | approve if the document head may leave the machine; otherwise Ollama |
| message with „ein anderer build läuft noch (30 s gewartet)“ | index file locked: another `build` holds it longer than 30 s | wait until the other build ends, then try again |
| `Konfiguration fehlerhaft: … erwartet …` | wrong type in `wikitila.toml` (e.g. `require = "title"` instead of a list) | set the value as in `config.example.toml` |
| `Warnung: unbekannte Sektion/unbekannter Schlüssel` | typo in `wikitila.toml` | check spelling — otherwise the value has no effect |
| `SQLite: file is not a database` / `malformed` | index damaged | `doctor --fix` or delete `.wikitila/` and `build` |
| `Register-Pfad nicht im Index` (status, doctor) | typo, file moved or ignored | correct the path in the register |
| `build` finds 0 files | `--root` wrong / `.graphifyignore` excludes everything | check paths |
| Hits from deleted files | index outdated | `build` |
| After the upgrade files are missing from the index, `build` reports them as „removed“ | they lie in a hidden folder (outside the scope since 0.5.0) | intended? otherwise `include_hidden` or a visible folder; `manifest` shows `excluded_hidden` |
| `Warnung: N Einträge nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?) …` (build) | file or folder could not be read; last index state remains | [Unreadable files](#unreadable-files): unlock, make available, set permissions, `build` |
| `Nicht lesbar: N …` (check) | the same from the comparison’s point of view | as above |
| `N Datei(en)/Ordner beim letzten Build nicht lesbar` (search) | the same from search’s point of view | verify hits from it against the original; fix the cause, `build` |
| Passages show passwords | `mask_secrets` off | `[privacy] mask_secrets = true` |
| `Index-Optionen geändert (index.max_chunk_chars: 450 → 120)` (build, check, status) | an `[index]`/`[corpus]` option changed after the last build; the stock would have kept running unchanged | `build` rebuilds in full (once); to measure the change only: an own config via `WIKITILA_CONFIG` with an own `[index] db` |
| Passages show phone numbers or e-mail addresses | `mask_contacts` is off by default (risk of false alarms on numbers in content) | `[privacy] mask_contacts = true` if the folder holds contact data and outputs are passed on |
| Entity assignments 0 | `graph.json` not rebuilt | first `wikitila_graph.py build`, then `wikitila.py build` |
| Entity assignments conspicuously low (relative to the document nodes) | graph paths do not match the index (old cache) or scope diverges | read `status` or `doctor` (graph notes), then the following two lines |
| `Graph: N Dokument-Knoten mit Entitäts-Kanten passen zu keiner indexierten Datei (Pfadformat oder Scope?) — Beispiel: …` (status) | the graph knows documents the index does not have: old cache with backslash paths or scope divergence | `wikitila_graph.py migrate-cache` (reports), on a finding `--write`, then `wikitila_graph.py build` and `wikitila.py build`; otherwise check scope (`.graphifyignore`, hidden folders) |
| `Graph und Index weichen ab: N indexierte Dateien ohne Dokument-Knoten im Graph (noch nicht extrahiert?), M Dokument-Knoten ohne Index-Datei (gelöscht, ignoriert oder versteckt?)` (status) | graph and index do not cover the same stock | not yet extracted files: `wikitila_graph.py run`; otherwise align scope |
| `FERTIG n ok, m fehlgeschlagen, … — erste Ursache: … — Details in graphify-out/wikitila_run.log, Rohantworten in graphify-out/wikitila_fehlgeschlagen.jsonl` (exit 1) | graph run: documents failed (service stopped, model missing, no JSON, HTTP error) | read the first cause and `art` in `wikitila_run_summary.json`; for `kein JSON … completion_tokens … Zeichen Reasoning` switch reasoning off via `--extra-json` (table above); restart the run (resumes) |
| `kein JSON in der Antwort (…)` on many documents, `verify` reports many `absent` | reasoning model or windows too small | `--extra-json` per provider (table above), try `--limit 1`; with `--window` larger windows or a different model |
| Graphify: `… has invalid file_type 'concept' - must be one of ['code','document','image','paper','rationale']` | graph cache from before the switch: entity nodes still carry `file_type: concept` | `wikitila_graph.py migrate-cache --write`, then `wikitila_graph.py build` and `wikitila.py build` |

## Security

- The index (`.wikitila/index.db`) contains full text (unmasked) — whoever passes it on passes on content. `.wikitila/` belongs in the target folder’s `.gitignore`; `init` adds it there if the folder is a Git repository. On POSIX the file is readable by the owner only (mode 0600).
- `graphify-out/` (graph cache, `GRAPH_REPORT.md`, run logs, `wikitila_run_summary.json`, backed-up raw answers) also contains document text: the cache the extracts with summaries, `wikitila_fehlgeschlagen.jsonl` the beginning of the model answer. `init` adds this folder to the `.gitignore` too (since 0.7.0); run `init` once on an existing folder. Keep it out of synchronisation like `.wikitila/`.
- All text fields of the output are masked: passages, headings, titles, entity labels in `why`.
- **What `mask_secrets` covers — and what not.** Keys and passwords are masked heuristically: patterns like `sk-…`, `AKIA…`, GitHub and Slack tokens, `passwort: …`, `token = …`, `api_key: …` and very long alphanumeric strings. **Not** masked are names, addresses and customer references: they are in the index as full text and appear unchanged in passages, headings and titles. Anyone who has such data in the folder must keep that in mind when passing on output — to agents, in chats, or to cloud models. Secrets and contact data do not belong in Markdown.
- **Contact data on request (`mask_contacts`, opt-in, ADR-016).** `[privacy] mask_contacts = true` additionally masks e-mail addresses, phone numbers and IBANs in all text outputs (`[maskiert]`; the file stays findable, the index unmasked). The rules deliberately hold back so that no evidence disappears: a phone number needs 7 to 15 digits with a leading `0`, `+` or `(` and a separator (no dates, no price chain like `549/899/1.199`, no year range), an IBAN needs a valid check digit. Phone numbers without a leading zero or plus (e.g. US numbers like `555-0132`) and pure digit strings without separators are **not** recognised. The default is off because the rules can hit numbers in content; the decision belongs to the folder.
- Symlinks leading out of the folder (or pointing to nothing) are not indexed and counted in the manifest as `symlink_outside_root`. Symlinks inside the folder remain allowed.
- Files over 600,000 bytes are skipped (checked before reading; `build`, `check` and `manifest` count alike). Hidden entries are outside the scope by default.
- Read commands (`search`, `coverage`, `eval`, `embed`, `status`, `doctor`) do not create an index, and a missing `--root` is not created (exception: `init`): if it is missing or empty, the call ends with exit code 2 instead of a seeming `nicht_belegt`. A question without search terms also ends with exit 2.
- Search and index run locally, nothing goes to a cloud. The graph build runs locally with Ollama; a cloud backend only with `--allow-cloud` (see above).
