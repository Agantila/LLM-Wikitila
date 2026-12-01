# Architecture (English)

LLM-Wikitila is a **local, evidence-oriented hybrid**: deterministic full-text search + authority/freshness resolution + an optional knowledge graph. Every component runs locally, without a service and without a model in the search runtime path.

![LLM-Wikitila stack composition](../diagrams/stack-komposition.en.png)

*Stack composition: editable source [diagrams/stack-komposition.en.excalidraw](../diagrams/stack-komposition.en.excalidraw) (excalidraw.com, drag and drop); regenerate with [diagrams/generate_diagram.py](../diagrams/generate_diagram.py). German variant: [stack-komposition.png](../diagrams/stack-komposition.png).*

## Components

| Component | Role | Technique |
|---|---|---|
| **Search core** | Full-text ranking | SQLite FTS5 / BM25, stem-prefix, Unicode/hyphen normalisation, weights title 6 · heading 3 · body 1; section → file mapping in the indexed `chunks` table (ADR-002) |
| **Office extraction** | direct text extraction (ADR-013) | `wikitila_extract.py`: `.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv`, `.rtf` pure standard library; `.pdf` optional via `pypdf`; raw-byte hashing |
| **Filename** | Makes identifiers findable (ADR numbers etc.) | Filename stem is indexed + small boost |
| **Link graph** | Deterministic links | Filenames (including Office), wikilinks, Markdown links, ADR numbers — incremental, no LLM (B-011) |
| **Entity graph** | Small ranking boost | Graphify entities (document → entity), weight 0.05 |
| **Authority register** | Canonical source, supersession, validity | `authority_register.json` (owner-curated) |
| **Answer gate** | Four answer statuses + abstention signals | model-free, deterministic |
| **Source manifest** | Coverage report | `manifest` → `.wikitila/source_manifest.json` |
| **Index/source consistency** | Detect drift | `check` (new/changed/removed, unreadable; exit 1 on drift) |
| **Write side** | Frontmatter convention for new files | `lint` (required fields from `[lint]` in wikitila.toml, two tiers violation/note, same reading view as the index) |
| **Setup** | set up a target folder idempotently | `init`: config, empty register, `.gitignore` entry, build, check, status |
| **Health check** | index, register, graph and scope in one pass | `doctor` with stable codes, `--deep`, `--fix`, `--lint` |
| **Knowledge graph** (optional) | Navigation, cross-references, lint candidates | Graphify + small local model, no thinking |

From the frontmatter, the index reads only `title`, `description`, `status` and `superseded_by` — as flat `key: value` lines (no lists, no nesting). `tags`, `type` and other fields have no effect on search (they work e.g. in Obsidian). `lint` checks exactly this reading view: required fields (`require`) are parsed with the same logic as the build, so "lint-clean = index-optimal" holds by construction.

## Data flow

```
Project folder (Markdown, untouched, canonical)
   │  .graphifyignore (one exclusion list for search and graph)
   ▼
wikitila_graph.py (optional)        wikitila.py build
   Ollama without thinking              sections → FTS5/BM25
   document → entities                 link graph + entity graph
   ▼                                    ▼
graphify-out/graph.json            .wikitila/index.db (one SQLite file)
   (navigation: path, explain)         + authority_register.json (owner)
   ▼                                    ▼
wikitila.py search "question"
   BM25 → filename → graph boost → authority register → answer gate
   Output: file, heading, original passages, flags, answer_status

wikitila.py check · doctor · init
   check: drift through exit code and JSON · doctor: findings with stable codes · init: idempotent setup
```

## Robustness

- **Unreadable entries stay in the index (ADR-012).** If reading a file or folder fails during `build` (locked, cloud placeholder offline, missing permissions), the entry keeps its last index state instead of disappearing; `removed` exists only for files that are certainly missing. The state is reported, not guessed: `build` warns on stderr, `status` shows a hint, `check` counts it as drift, `search` warns, and machine-readable it sits in the key `unreadable`.
- **Operator errors are not an answer status.** A question without search terms (empty or stop words only) exits with 2 instead of a seemingly valid `nicht_belegt` (ADR-003). A locked index ("another build is still running") gets its own message.
- These changes do not raise the index format: an upgrade costs only the incremental build (ADR-006).
- **Signals instead of text (ADR-007).** `check` exits 1 on drift and returns its lists as JSON; `doctor` exits 1 on an issue. Every degraded state has an exit code, a JSON field or a warning — a finding that exists only in the text counts as not signalled.
- **One scope for index and graph (ADR-011, ADR-013).** Hidden files and folders (name starting with a dot) are outside the index by default; `[corpus] include_hidden` takes individual names back. Before, a deleted note in `.trash/` answered as `belegt`. Office files in scope are read by both `wikitila.py` and `wikitila_graph.py` via `wikitila_extract.py`; deterministically unextractable files (`fehlendes_paket`, `verschluesselt`, `beschaedigt`, `leer_extrahierbar`) are reported separately from I/O errors (`unreadable`) and do not cause endless drift in `check`.
- **Index file for the owner only.** `build` sets mode 0600 on POSIX; the file contains full text.
- **Prompt-injection fencing in the graph.** `wikitila_graph.py` wraps document contents in `<document>` tags (escaping inner closing tags) so external Office/PDF files remain isolated as source data. Optionally, `wikitila_graph.py build --consolidate` deterministically merges multi-word entities of the same type.

## Graph interface

`wikitila_graph.py` writes `graphify-out/graph.json`; `wikitila.py build` reads the document-entity edges from it. The interface between the two is the relative path:

- **`source_file` is always POSIX-relative** (forward slash, relative to the folder), on every operating system — under Windows the paths used to carry backslashes and matched no indexed file. The index still reads old caches; `wikitila_graph.py migrate-cache` reports them and rewrites them with `--write`.
- **Entity nodes carry `file_type: rationale`** instead of `concept`, a type Graphify does not know. The index recognizes entities in both forms; old caches remain readable.
- **Diagnosis:** `status` reports document nodes with entity edges but no indexed file (path format or scope?) and the divergence between graph and index; `--json` carries them under `graph` (`present`, `documents`, `entity_edges`, `resolved_entity_edges`, `only_index`, `only_graph`).
- **Selectable backend (ADR-009):** `run` and `bench` speak Ollama (default) or an OpenAI-compatible chat-completions backend. A host outside localhost requires `--allow-cloud` (otherwise exit 2, before any document leaves the machine); the key comes from an environment variable. Up to three attempts per document, invalid JSON is repaired once; `graphify-out/wikitila_run_summary.json` holds counts and error types.
- **Limit:** the cache key contains the platform's own path form. After a change of operating system, `run` extracts again.

## Design decisions (with measurement evidence)

1. **No vector-store service.** 26,000 sections as vectors are 80 MB; brute force takes 25 ms. An embedding only helped in an early measurement with large sections (up to +0.18 MRR); the final pipeline reached R@10 1.00 without it. If ever needed: vectors as a table in the same SQLite file (optional, off).
2. **No model in the runtime path.** Decision models (`laya:latest`, `tev1:0.8b`) worsened ranking (MRR 0.659/0.617 vs. 0.794) and answer gating (AUC 0.70/0.78 vs. 0.94). Models are only used for the one-time graph build and an optional maintenance lint.
3. **Authority ≠ relevance.** BM25, link count, graph centrality, and date do not establish factual validity. Only the owner-curated register decides `canonical`/supersession/validity.
4. **RRF ≠ confidence.** The visible `score` is a rank value (Reciprocal Rank Fusion), not a probability. The answer gate uses `bm25_top` and structural signals, never the RRF value as a percentage.
5. **"Nothing found" ≠ "nothing exists".** Missing hits never justify a non-existence claim. The status is `nicht_belegt`, never "does not exist".
6. **Evidence-backed answer as the unit of acceptance.** A correct file without the answer-bearing passage is not a hit. Therefore up to three original passages are returned per file.

## Answer contract

| Status | Meaning |
|---|---|
| `belegt` | File, heading, and quoted original passage present |
| `widersprüchlich` | Multiple values found; resolution visible (`überholt durch`, `kanonisch`). A superseded source in the results is visible and is flagged via `superseded_in_results`/`resolved_by_authority` |
| `belegt_gueltigkeit_unbestaetigt` | Evidence present, factual validity open (`proposed`, unconfirmed) |
| `nicht_belegt` | No reliable answer in the repository |

Signals for the agent: `unmatched_terms` (term missing from the whole corpus), `top1_missing_terms` (term missing from the top-1 result), `term_coverage`/`uncovered` (coverage grade: which term has no co-located evidence in the same chunk — analogous to Auto Ontology's `check_answerable`), `bm25_top` (raw relevance value), `trace` (resolved register rules and the answer gate's reason), and `superseded_in_results`/`resolved_by_authority` (is a superseded file in the results, and does every one of them also have its successor in the results — then `widersprüchlich` is a visibly resolved supersession, not an unexplained contradiction). Near-topic questions ("safe zones for Pinterest") cannot be rejected lexically without semantics — the agent decides the abstention based on these signals; the coverage grade makes it verifiable. Check coverage without ranking first with `wikitila.py coverage "question"`.

**Answer gate rule (ADR-008, opt-in).** With `[rank] abstain_min_len` (default 0 = off) a question becomes `nicht_belegt` when a term is unknown to the index, long enough, and term coverage is below `abstain_max_coverage`. The OR query of the search otherwise returns a hit for almost every question and therefore `belegt`. Thresholds belong to the vault: choose them on the calibration part of the catalog (`validate_catalog.py --split`, `--sweep-gate`), confirm them on the holdout.
