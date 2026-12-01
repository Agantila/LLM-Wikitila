# Operations and Maintenance (English)

## Rhythm

| When | What | Duration |
|---|---|---|
| after each work session with new/changed files | `python3 wikitila.py --root <folder> build` (incremental) | seconds |
| monthly | `python3 wikitila.py --root <folder> manifest` — check coverage and exclusions | under 1 minute |
| before reliable answers / in hooks | `python3 wikitila.py --root <folder> check` — detect drift | under 1 minute |
| after work sessions with new files | `python3 wikitila.py --root <folder> lint --all` — write side: frontmatter convention (fix violations, notes optional) | seconds |
| after larger changes or weekly | Graph: `wikitila_graph.py run` (changed files only; exits 1 if documents failed), then `build`, then `wikitila.py build` | minutes |

On Windows the interpreter is called `python` or `py -3` instead of `python3` (see [Installation](installation.en.md#windows)); `./install.sh` and the `./wikitila` wrapper select it themselves.

**After upgrading LLM-Wikitila**, the first `build` rebuilds the index once from scratch if the index format changed (message `Indexformat … → …: Vollneubau`, ADR-006). `status` and `check` report an outdated format beforehand. A graph cache from a version before the switch to POSIX paths and `rationale` nodes is reported by `wikitila_graph.py migrate-cache` and rewritten with `--write` (see [Installation](installation.en.md)). If you use embeddings, run `embed` again afterwards.

**Exit codes:** 0 = ok · 1 = check criterion violated: `lint` found violations, `validate_catalog.py --gate` failed, `wikitila_graph.py run` has failed documents · 2 = usage, configuration, or environment error (message `FEHLER: …`, no traceback), e.g. missing index or a question without search terms; the same in `wikitila_graph.py` (Graphify missing, Ollama unreachable, folder not found) · 130 = interrupted (Ctrl-C). `check` deliberately stays 0 on drift (including unreadable entries) and reports both in the text.

No service, no autostart needed. For automation, a cron entry or git hook that runs `build` suffices; the graph run does not belong in a hook (GPU, long runtime).

## How agents use it

1. `python3 wikitila.py --root <folder> search "<question>" -k 5 --json` returns file, heading, passages, and reason.
2. Open only the named files — the original passage is the quote.
3. Connections: `graphify path "A" "B"` and `graphify explain "X"` on `graphify-out/graph.json` (only if the graph was built).
4. Read the flags: `überholt durch …` → read the newer file; `kanonisch` → authoritative source; `veraltet`/`Gültigkeit nicht bestätigt` → factual validity open.
5. Read `Antwortstatus`: `nicht_belegt` → no reliable answer; `widersprüchlich` → multiple values with resolution; `belegt_gueltigkeit_unbestaetigt` → evidence present, validity open. The notes `Begriffe ohne Treffer …`, `Begriffe nicht im Top-1-Ergebnis …`, and `Begriffe ohne ko-lokalen Beleg …` (`term_coverage`/`uncovered`) show where the agent must abstain itself. Before the actual search, `wikitila.py coverage "question"` checks coverage cheaply.
6. Read `warnings`: the warning `N Datei(en)/Ordner beim letzten Build nicht lesbar — letzter Indexstand` means part of the index is of unknown freshness (see [Unreadable files](#unreadable-files)).

## Conflict and freshness resolution

**Freshness:** time-dependent facts (prices, legal status, metrics) get `stale_after` + `verified_at` in the register. Exceeded → answer status "evidence found, current validity not confirmed". A fresh index only proves that current files were read in — never factual validity.

**Conflict:** show both values with source, date, and authority; resolve via the register (`supersedes`/`superseded_by` + owner's `authority_confirmed`). Conflicts are never silently resolved by majority, graph, or model.

**Making a resolved supersession visible.** `widersprüchlich` means "multiple values found, resolution visible" — not "the sources contradict each other unexplained". The status also applies when a superseded file is part of the results; that is not an acceptance error. Since 0.4.2 search shows the resolution in two fields:

| Field | Meaning |
|---|---|
| `superseded_in_results` | Paths of the superseded files present in the results |
| `resolved_by_authority` | `true` if **every** superseded file also has its successor in the results |

In the text there is a line `Auflösung: <old> → <new> (Nachfolgerin im Ergebnis)` or `(Nachfolgerin nicht im Ergebnis)`. With `resolved_by_authority: true` the agent names both values with sources and the successor as the current state. With `false` the successor is missing from the results: look for it specifically (path from `superseded_by` or the register) or leave the statement open.

## Operating scenarios

### Single-index operation with an on-demand bridge

A large source stock (archive, raw data, e.g. `raw/`) does not have to be indexed permanently. The pattern: **one** maintained index for the wiki; the archive stays untouched and is indexed only for the rare evidence lookup.

1. **Take the archive out of scope.** `.graphifyignore` in the folder gets a line like `raw/`. The same file applies to search and graph.
2. **Create the index outside the archive.** `WIKITILA_CONFIG` points to a config whose `[index] db` lies outside the archive. `build` creates only this file, `manifest` writes `source_manifest.json` next to it — the archive stays untouched.

```bash
# once: create the config outside the archive (any path, just not inside the archive)
cat > /path/outside/archive.toml <<'EOF'
[index]
db = "/path/outside/archive-index/index.db"
EOF

# on demand: build and search the archive index
WIKITILA_CONFIG=/path/outside/archive.toml python3 wikitila.py --root /path/to/archive build
WIKITILA_CONFIG=/path/outside/archive.toml python3 wikitila.py --root /path/to/archive search "term" -k 5
```

Rules: `WIKITILA_CONFIG` **replaces** the folder's `wikitila.toml` entirely; all other values come from the defaults. `.graphifyignore` and `authority_register.json` are still read from the folder. A relative `db` would be relative to `--root`; `~` is not expanded — use an absolute path or `../…`.

3. **Refresh rarely.** The first build of a large archive takes minutes to hours and does not belong in a nightly cron with a tight time limit. Refresh archive indexes weekly or before a lookup, not in the daily rhythm.
4. **Inside the archive, ripgrep is the standard route.** For a quick lookup `rg -i "term" raw/` is enough. The index pays off when passages with answer status and register resolution are needed (evidence lookup).

### Concurrent writers

`build` and `check` are **not atomic** against concurrent writers: if another session, a sync, or a hook writes a file between `build` and `check`, `check` reports drift although the index was just built. This is correct behavior (the index lags behind), not an error. **Repeat once** when drift shows up right after a build (`build`, then `check`) before treating it as a finding — in cron launchers, do not rebuild or raise an alarm on the first drift.

If another `build` is still running, the call waits up to 30 s for the index file and then reports it with its own hint ("another build is still running (waited 30 s)"): wait until the other build ends, then retry.

### Cloud drives and network folders

- **Exclude `.wikitila/` from synchronization** (OneDrive, Dropbox, Google Drive, Syncthing). The index changes on every build, is useless on other devices, and contains full text — permanent sync for nothing.
- **On-demand placeholders download the entire stock when indexing.** With OneDrive ("Files On-Demand") or Google Drive in streaming mode, files without local content are still files for `build`: the first build fetches all of them — traffic and time for large folders. Either make the folder fully available locally first ("Always keep on this device") or plan for it. Offline placeholders fail on read and keep their last index state (see below).
- **Network folders (SMB, NFS) build slowly**: every file is read and hashed. Index a local folder for continuous operation or choose longer intervals.

## Unreadable files

If reading a file or folder fails during `build` — locked by a program, cloud placeholder offline, missing permissions — it does **not** disappear from the index: it keeps its last index state (ADR-012). Otherwise a read error would be indistinguishable from a deletion; that is why it is reported instead of guessed.

| Command | What appears |
|---|---|
| `build` | warning on stderr: `Warnung: N Einträge nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?) — letzter Indexstand bleibt im Index: …`; with `--json` the list of paths is in the key `unreadable` |
| `status` | `Hinweis: Beim letzten Build nicht lesbar (letzter Indexstand): …` |
| `check` | line `Nicht lesbar: N …`; counts as drift, the exit code stays 0 |
| `search` | warning `N Datei(en)/Ordner beim letzten Build nicht lesbar — letzter Indexstand` |
| `lint --all` | skips unreadable entries; in the text `, N nicht lesbar` (only when N > 0), in JSON the count in the key `unreadable` |

The affected part of the index is of unknown freshness: quote hits from it with care and verify against the original. **Fix:** unlock the file, make the placeholder available locally, or set permissions, then `build` — the entry is read again and the warning disappears. Only when the file is readable again or certainly missing does the next `build` clear the state.

**No last state after a full rebuild:** when a format change empties the whole index (ADR-006), there is nothing to keep. The entries are then missing from the index, the warning says `fehlen nach dem Vollneubau im Index`, and `search` gives no corresponding warning. The next `build` reads them again as soon as they are readable.

**Permanently unreadable:** a folder that never becomes readable (e.g. missing permissions) keeps `check` reporting drift. If that is intended, add it to `.graphifyignore`.

## Machine-readable output

With `--json`, stdout carries **only the JSON object**; warnings and hints still go to stderr (and, where mentioned, are also in the object). Never parse output by text search — use the keys.

| Command | Keys |
|---|---|
| `search --json` | `results` (per hit file, `heading`, `passages`, `score`, `why`), `answer_status`, `superseded_in_results`, `resolved_by_authority`, `unmatched_terms`, `top1_missing_terms`, `term_coverage`, `uncovered`, `uncovered_hint`, `trace`, `bm25_top`, `note`, `warnings`, `ms` |
| `build --json` | `format`, `version`, `full_rebuild` (true after a format-triggered full rebuild), `files`, `changed`, `removed` (list), `unreadable` (list), `chunks`, `link_edges`, `entity_assignments`, `seconds` |
| `status --json` | `version`, `index_format`, `format_current`, `built`, `files`, `chunks`, `link_edges`, `entity_assignments`, `vectors`, `hints` (list of hints, also printed as text), `graph` with `present`, `documents`, `entity_edges`, `resolved_entity_edges`, `only_index`, `only_graph` (with an unreadable `graph.json` the numbers are `null`) |
| `manifest --json` | the manifest object, the same one `manifest` writes as `.wikitila/source_manifest.json` |
| `lint --all --json` | `checked`, `ok`, `notes`, `violations`, `excluded`, `unreadable`, `files` (per file `path`, `errors`, `notes`) |
| `lint <file> --json` | `path`, `errors`, `notes`; for excluded files additionally `excluded: true` |

Not machine-readable yet: `check` reports drift and unreadable entries in the text (exit code 0).

## Write side: generated files and workflow statuses

- **Never edit generated files by hand** (extracts, parts, scaffolding from a generator, e.g. a folder `.wikitila-parts/`). There are two routes: exclude them under `[lint] exclude` in `wikitila.toml` (patterns on file name or relative path, case-insensitive, e.g. `".wikitila-parts/*"`) or have the generator write a `description` so they meet the convention.
- **`status_values` is configurable.** The default `draft`, `stable`, `deprecated`, `superseded` is a recommendation, not a law: a project's workflow statuses (open, running, parked, waiting-for-…) are legitimate — add them to `status_values`. A status outside the list is a note, not a violation, and does not affect the exit code. The index downweights `superseded`.
- **Goal:** `lint --all` without violations. Notes are allowed.

## Error catalog

| Symptom | Cause | Fix |
|---|---|---|
| `no such module: fts5` / `kein sqlite3-Modul` | Python without SQLite/FTS5 (e.g. self-built pyenv) | another Python ≥ 3.11, e.g. `PYTHON=/usr/bin/python3` |
| `FEHLER: …` with exit 2 right at the call, the question is empty or stop words only | `search`/`coverage` without search terms | ask with at least one search term — an operator error is not an answer status |
| Message containing "ein anderer build läuft noch (30 s gewartet)" | index file locked: another `build` holds it longer than 30 s | wait until the other build ends, then retry |
| `Konfiguration fehlerhaft: … erwartet …` | wrong type in `wikitila.toml` (e.g. `require = "title"` instead of a list) | set the value as in `config.example.toml` |
| `Warnung: unbekannte Sektion/unbekannter Schlüssel` | typo in `wikitila.toml` | check spelling — otherwise the value has no effect |
| `SQLite: file is not a database` / `malformed` | index corrupted | delete `.wikitila/`, `build` |
| `Register-Pfad nicht im Index` (status) | typo, file moved or ignored | fix the path in the register |
| `build` finds 0 files | Wrong `--root` / `.graphifyignore` excludes everything | Check paths |
| Hits from deleted files | Stale index | `build` |
| `Warnung: N Einträge nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?) …` (build) | file or folder could not be read; last index state kept | [Unreadable files](#unreadable-files): unlock, make available, set permissions, `build` |
| `Nicht lesbar: N …` (check) | same, from the check's point of view | as above |
| `N Datei(en)/Ordner beim letzten Build nicht lesbar` (search) | same, from the search's point of view | verify hits against the original; fix the cause, `build` |
| Snippets show passwords | `mask_secrets` off | `[privacy] mask_secrets = true` |
| Entity mappings are 0 | `graph.json` not rebuilt | Run `wikitila_graph.py build`, then `wikitila.py build` |
| Entity mappings conspicuously low (relative to the document nodes) | graph paths do not match the index (old cache) or the scope differs | read `status` (graph hints), then the next two rows |
| `Graph: N Dokument-Knoten mit Entitäts-Kanten passen zu keiner indexierten Datei (Pfadformat oder Scope?) — Beispiel: …` (status) | The graph knows documents the index does not have: old cache with backslash paths or scope difference | `wikitila_graph.py migrate-cache` (reports), `--write` if it finds something, then `wikitila_graph.py build` and `wikitila.py build`; otherwise check the scope (`.graphifyignore`, hidden folders) |
| `Graph und Index weichen ab: N indexierte Dateien ohne Dokument-Knoten im Graph (noch nicht extrahiert?), M Dokument-Knoten ohne Index-Datei (gelöscht, ignoriert oder versteckt?)` (status) | Graph and index do not cover the same stock | not yet extracted files: `wikitila_graph.py run`; otherwise align the scope |
| `FERTIG n ok, m fehlgeschlagen, … — erste Ursache: … — Details in graphify-out/wikitila_run.log` (exit 1) | Graph run: documents failed (Ollama stopped, model missing, no valid JSON answer) | read the first cause on the console, `ollama list`, restart the run (resumes) |
| Graphify: `… has invalid file_type 'concept' - must be one of ['code','document','image','paper','rationale']` | Graph cache from before the switch: entity nodes still carry `file_type: concept` | `wikitila_graph.py migrate-cache --write`, then `wikitila_graph.py build` and `wikitila.py build` |

## Security

- The index (`.wikitila/index.db`) contains full text (unmasked) — whoever receives it receives its contents. `.wikitila/` belongs in the target folder's `.gitignore`; `install.sh` adds it there if the folder is a Git repo.
- Masking applies to all text fields of the output: passages, headings, titles, entity labels in `why`.
- **What `mask_secrets` covers — and what it does not.** It masks keys and passwords heuristically: patterns like `sk-…`, `AKIA…`, GitHub and Slack tokens, `passwort: …`, `token = …`, `api_key: …`, and very long alphanumeric strings. **Not** masked are e-mail addresses, phone numbers, and other personal data (names, addresses, customer references): they sit in the index as full text and appear unchanged in passages, headings, and titles. If your folder holds such data, keep that in mind when passing output on — to agents, into chats, or to cloud models. Secrets and contact data do not belong in Markdown.
- Symlinks pointing outside the folder (or nowhere) are not indexed and are counted as `symlink_outside_root` in the manifest. Symlinks inside the folder remain allowed.
- Files over 600,000 bytes are skipped (checked before reading; `build`, `check`, and `manifest` count the same way).
- Read commands (`search`, `coverage`, `eval`, `embed`, `status`) never create an index, and a non-existent `--root` is never created: if it is missing or empty, the call exits with code 2 instead of a seemingly valid `nicht_belegt`. A question without search terms also exits with 2.
- Snippets mask keys and passwords (`mask_secrets`, on by default); the files themselves remain findable.
- Everything runs locally, nothing goes to the cloud.
