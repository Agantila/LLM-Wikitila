# Agentic Setup and Operations (English)

This file is the working guide for **AI agents** (Hermes, Claude, Cursor, etc.) that set up, use, or maintain LLM-Wikitila in a project. (German version: [docs/agentic-setup.de.md](agentic-setup.de.md).)

## 0. Setup prompt — paste into any agent harness

For the optimal setup, **one** prompt is enough. Copy the block unchanged into Claude Code, Codex, Cursor, Hermes, or any other agent harness. The agent clarifies the open questions with you before it writes anything — the questions double as the requirements checklist for an optimal LLM wiki.

```text
Set up LLM-Wikitila optimally in this folder (local, evidence-backed search over Markdown).
Source of truth: https://github.com/Agantila/LLM-Wikitila (docs/ + skills/llm-wikitila/).
Answer contract: belegt · widersprüchlich · belegt_gueltigkeit_unbestaetigt · nicht_belegt.

Work in this order and ASK about every open point before writing:

1. ROOT & SCOPE
   - Which folder is the canonical vault? (Default: the current folder.)
   - Which file types? (Default: .md, .txt plus the standard Office formats .docx/.xlsx/.pptx/.odt/.ods/.odp/.csv/.tsv/.rtf
     with zero extra packages, and .pdf with optional `pip install pypdf`; legacy binary formats .doc/.xls/.ppt count as
     exclusions in the manifest. An existing wikitila.toml keeps its configured include_ext until it is extended there.)
   - What must go? → create/maintain .graphifyignore (node_modules, third-party code, copies, archives).
   - Hidden folders (name starting with a dot: .trash, .obsidian, .wikitila-parts …) are not in
     the index by default — deleted notes must not answer. Put only what search really needs into
     [corpus] include_hidden; store generated material (PDF excerpts, parts) in a visible place.
   - Large source stock (archive, raw/)? → do not index permanently: take it out of scope and
     build it on demand with a config outside (docs/operations: single-index operation with an on-demand bridge).
   - Is the folder in a cloud drive? → exclude .wikitila/ from synchronisation.

2. TOOLING
   - Clarify the platform: under Windows the interpreter is python or py -3 (python3 is often only
     the Store alias); paths in the form C:/… .
   - git clone https://github.com/Agantila/LLM-Wikitila.git — one tool copy, on a release
     (or ./install.sh <folder>; under Windows wikitila.cmd or python wikitila.py --root <folder> init).
   - Create wikitila.toml only for real deviations from config.example.toml.

3. AUTHORITY (the core)
   - Which files are authoritative (prices, decisions, figures, definitions)?
   - Which sources are outdated, which supersedes what?
   - Which facts are time-dependent (stale_after / review date)?
   → fill authority_register.json. ONLY the human owner sets authority_confirmed: true.

4. WRITE CONTRACT (search quality is created at write time)
   - Frontmatter minimum for new files: mandatory `title` and `description`
     as flat lines (`description` in quotes — an unquoted colon breaks strict
     YAML parsers), recommended `type`, `status`, `tags`.
     The index reads only title/description/status/superseded_by from frontmatter.
   - Anchor the convention in the folder’s entry files
     (AGENTS.md/CLAUDE.md, only with the owner’s approval): without this reference
     agents never see the duty, and new files are created without a schema.
   - Set up checks: wikitila.py preflight <file> (combines lint + verify + conflict pre-check)
     for every new file, wikitila.py lint --all and verify --all as recurring target/actual reports,
     and wikitila.py triage for open human decisions (expired stale_after, unconfirmed register
     proposals, authority conflicts). Mandatory fields, exceptions and start date in wikitila.toml
     ([lint], [verify]); add the project’s workflow states to status_values.

5. INDEX & CHECKS
   - wikitila.py --root <folder> build
   - wikitila.py --root <folder> manifest   (coverage: what is excluded and why)
   - wikitila.py --root <folder> check      (exit 0 = current, exit 1 = drift)
   - wikitila.py --root <folder> doctor     (no BEFUND; read the notes)
   - add .wikitila/ to .gitignore.

6. ACCEPTANCE
   - Create a question catalog (JSONL, ~50 cases: positiv/authority/coverage/negativ) with the owner.
   - Split the catalog: python3 validate_catalog.py --catalog <catalog> --split --out-dir <folder>
     (calibration for choosing, holdout only for confirming).
   - Measure: python3 validate_catalog.py --root . --catalog <calibration> --explain
     Targets belong to the vault: the first measurement is the baseline, the gate checks it
     (--min-r10, --min-mrr). Follow up missed cases by class
     (nicht_im_index, vokabular, fenster, ranking).
   - Do not trust answer status belegt blindly: search joins terms with OR and
     almost always finds something. Read unmatched_terms, top1_missing_terms and term_coverage.
   - Answer gate rule only after measurement: --sweep-gate on the calibration part, confirm on
     the holdout, then set [rank] abstain_min_len / abstain_max_coverage.

7. GRAPH (optional, never as an evidence source)
   - Only with explicit approval; name the duration first (≈0.3 documents/s with Ollama).
     wikitila_graph.py run --dry-run shows the plan without a call.
   - Backend: Ollama (local) or OpenAI-compatible. A cloud backend needs the owner’s explicit
     approval (--allow-cloud): the head of every document leaves the machine.
     Reasoning models: switch reasoning off via --extra-json.
   - wikitila_graph.py run --model <model>, then build, then wikitila.py build.
   - Proof: status shows entity assignments > 0 and no graph note.

REPORT AT THE END (evidence per line):
- Tool: version, platform, doctor (ok or findings)
- Index: files, sections, drift (exit code of check), lint --all (violations/notes)
- Graph (if built): backend, documents, assignments, graph notes
- Acceptance: R@10, MRR, passages, answer status, negatives — against the vault’s targets
- Open points and decisions of the owner
Rules: never evaluate/test on a real vault; never write negative-test keywords into indexed docs.
```

Tip: `coverage "question"` checks answer coverage up-front without ranking — useful when an agent classifies a question as unanswerable.

## 0b. Upgrade prompt — migrate an existing LLM wiki/second brain onto the Wikitila stack

For a **migration** (legacy search layer `sbs_search.py`/`second_brain_stack`, `.sbs/`, `SBS_*`, or an existing second brain without evidence-backed search), copy this block into any agent harness:

```text
Lift this existing LLM wiki/second brain onto the LLM-Wikitila stack and check the integration.
Source of truth: https://github.com/Agantila/LLM-Wikitila (docs/ + skills/llm-wikitila/).

STEP 0 — RECORD THE EXISTING STATE (inventory first, delete nothing):
- Old search layer present? (sbs_search.py, second_brain_stack, .sbs/, SBS_ROOT/SBS_NUM_*)
- Where is the existing index? (.sbs/index.db or .wikitila/index.db)
- Is there graphify-out/graph.json? (do not overwrite, back up first)
- Is there authority_register.json? Which entries, which authority_confirmed?
- Which documentation refers to the old search layer (commands, paths, environment variables)?
- Local changes in the tool clone? (git status, git log origin/main..HEAD)
  Collect unpushed fixes before replacing anything and report them upstream — otherwise they are lost.
  Two tool copies? → one, versioned. Platform: under Windows python or py -3.

STEP 1 — MIGRATE:
- git clone https://github.com/Agantila/LLM-Wikitila.git  (or ./install.sh <folder>).
- Index location .wikitila/index.db; .wikitila/ in .gitignore. Archive/delete old .sbs/ only after asking.
- Create wikitila.toml only with real deviations; replace SBS_* → WIKITILA_*.
- graph.json stays under graphify-out/ and is only read at build — back it up before every build.
- Graph present: wikitila_graph.py migrate-cache (reports old caches; --write rewrites them).

STEP 2 — INDEX & VERIFICATION:
- wikitila.py --root <folder> build   (rebuilds completely when the index format changed; status shows it beforehand)
  Check the number “removed” in the build report: hidden folders are no longer in the index
  since 0.5.0 — set [corpus] include_hidden if needed, or create the folder visibly.
  The build report also names PDFs without installed pypdf and encrypted, damaged or textless Office files
  („unextractable“) — install pypdf or repair the file, then build.
- wikitila.py --root <folder> manifest
- wikitila.py --root <folder> check    (exit 0 = current; exit 1 = drift → build again)
- wikitila.py --root <folder> doctor   (no BEFUND)
- Search samples: 5–10 real questions against known answers; coverage "question" for the unanswerable.

STEP 3 — FOLLOW UP REFERENCES:
- Switch documentation references to the old search layer to wikitila.py/--root/WIKITILA_*.
- Check MASTER.md/overview, setup and operations docs, skill files; replace dead paths.
- Change AGENTS.md/CLAUDE.md only with approval.

STEP 4 — WRITE CONTRACT:
- Frontmatter minimum as in the setup prompt: mandatory `title`/`description`
  as flat lines, `description` in quotes (colon trap).
  The index reads only title/description/status/superseded_by.
- Anchor the convention in AGENTS.md/CLAUDE.md (with approval) — otherwise agents
  never see the duty and new files are created without a schema.
- Run wikitila.py lint --all as a target/actual report over the stock;
  follow up violations by priority (mandatory fields/exceptions/workflow states in wikitila.toml, [lint]).
- Add one case to the acceptance catalog whose answer is reachable only through description
  or status.

STEP 5 — ACCEPTANCE:
- Take over or create a question catalog (JSONL, ~50 cases), then split it:
  validate_catalog.py --split --out-dir <folder> (calibration and holdout).
- python3 validate_catalog.py --root . --catalog <calibration> --explain
  Targets belong to the vault (first measurement = baseline, gate with --min-r10/--min-mrr).
- Answer gate rule only after measurement (--sweep-gate on the calibration part, confirm on the holdout).
- Analyse missed cases (register, scope, dead paths) and follow up.

REPORT AT THE END: what was migrated, tool (version, platform, doctor), index state, drift,
measurements against the vault’s targets, open points.
Rules: never evaluate/test on a real vault; delete old artifacts only with approval.
```

## 1. Installation by an agent

```bash
# Target folder = the customer's project/second-brain folder
./install.sh /path/to/project-folder        # idempotent, selects the interpreter; shell around `init`
python3 wikitila.py --root /path/to/project-folder init   # the same without Bash (under Windows: wikitila.cmd)
python3 wikitila.py --root /path/to/project-folder search "Test question" -k 5
```

After that, mandatory:

1. Fill `authority_register.json` in the target folder (schema: `docs/authority-register.en.md`). Without entries, no `kanonisch`/`überholt durch` effect.
2. Check/create `.graphifyignore` in the target folder (third-party code, copies, `node_modules`, `*.js`).
3. Run `python3 wikitila.py --root . manifest` + `check` + `doctor` — check coverage, drift (exit code) and health.

## 2. Usage

```bash
python3 wikitila.py --root <folder> search "question" -k 5 --json   # search (~20 ms)
python3 wikitila.py --root <folder> build                           # update index
python3 wikitila.py --root <folder> manifest                        # coverage report
python3 wikitila.py --root <folder> check [--json]                # index/source consistency; exit 1 on drift
python3 wikitila.py --root <folder> status                          # index state and notes
python3 wikitila.py --root <folder> doctor [--deep] [--fix]       # health check; exit 1 on an issue
```

Answer fields: `results` (file, `heading`, `passages` = original passages, `score`, `why`), `answer_status`, `unmatched_terms`, `top1_missing_terms`, `term_coverage`/`uncovered` (coverage grade), `trace` (register rules + answer-gate reason), `bm25_top`. Flags per hit: `canonical`, `stale`, `unverified`, `superseded_by`, `authority`, `verified_at`. Pre-flight without ranking: `wikitila.py --root <folder> coverage "question"`. Since 0.5.0, `superseded_in_results` and `resolved_by_authority` show whether a superseded file is in the results and its successor too.

## 3. Answer contract (binding for agents)

- **Evidence-backed statement as the unit:** every factual core statement with file, heading, and original passage; copy numbers, dates, names, and IDs exactly. Separate evidence, inference, and recommendation.
- **Four answer statuses:** `belegt` · `widersprüchlich` (name both values with sources and resolution) · `belegt_gueltigkeit_unbestaetigt` · `nicht_belegt` ("not reliably evidenced in the repository" — never "does not exist").
- **Abstention:** `nicht_belegt` on an empty result — and never ask an empty question in the first place (exit 2, a usage error is not an answer status). Search joins terms with OR and almost always finds something: `belegt` means „a hit matches one term“, not „the question is answered“. With `unmatched_terms` (term unknown to the whole index), `top1_missing_terms` (term missing from the top-1 result, e.g. "pinterest") and low `term_coverage`, abstain yourself: the passage then does not support the question. If the vault has the answer gate rule switched on (`[rank] abstain_min_len`), `trace.gate` names the unknown term that led to `nicht_belegt`.
- **Flags:** `überholt durch …` → read the successor; `kanonisch` → authoritative source; `veraltet`/`Gültigkeit nicht bestätigt` → leave validity open.
- **`score` is an RRF rank value** — never present it as confidence or a percentage.
- **No write-back** of auto-generated answers as new knowledge without human review.

## 4. Maintaining the authority register

- **Propose:** new entry with `authority_confirmed: false`, `note` with evidence (id, scope, canonical, owner).
- **Only the human owner** sets `authority_confirmed: true`, `verified_at`, `authority`, `supersedes`.
- Also update the file frontmatter (`supersedes`/`superseded_by`) on supersession.
- Check `stale_after` dates monthly.

## 5. Validation

- Create a question catalog (JSONL, schema: `docs/validation.en.md`), split it with `--split` into calibration and holdout, and measure with `python3 validate_catalog.py --root . --catalog <calibration> --explain` (file recall, passage presence, coverage/negatives, answer status; missed cases by class).
- Targets belong to the vault: the first measurement is the baseline, `--gate --min-r10 X --min-mrr Y` checks it. Choose thresholds for the answer gate with `--sweep-gate` on the calibration part only and confirm them on the holdout.
- Fixed measurement values do not belong in documentation or instructions: they age with every run. The current state of the tool chain is in the CI ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)), that of the owner catalog in `pm/STATUS.md`; the lessons from the measurements in `docs/validation.en.md`. MRR stayed below the self-set target in the owner measurement (backlog B-010).
- File recall is **not** proof of answer quality.

## 6. Knowledge graph (optional)

```bash
python3 wikitila_graph.py run --model maternion/ling-3.0-tiny:8b --workers 2   # resumable
python3 wikitila_graph.py build
python3 wikitila.py --root <folder> build
```

The graph is **navigation** (path/explain), never an evidence source. The first run takes time (≈0.3 documents/s with Ollama); state the runtime up front and make clear that search works without the graph. `graph.json` is overwritten on build — back it up first. `run` exits 1 if documents failed (counts and error types in `graphify-out/wikitila_run_summary.json`).

Without Ollama an OpenAI-compatible backend works — only with the owner’s explicit approval:

```bash
python3 wikitila_graph.py run --backend openai --url https://api.provider.example/v1 --model <model> \
    --extra-json '{"thinking": {"type": "disabled"}}' --allow-cloud
```

`--allow-cloud` confirms that the head of every document leaves the machine; without the switch the call exits 2. `--dry-run` shows the plan (backend, documents, calls without and with `--window`, estimated duration) without a call. Reasoning models: switch reasoning off via `--extra-json` (table per provider in [Operations](operations.en.md#knowledge-graph-backend-and-run); the fields are provider-specific, check with `--limit 1` first). Proof afterwards: `status` shows entity assignments > 0 and no graph note; `wikitila_graph.py stats` names the graph figures; `wikitila_graph.py verify` says whether the graph’s entities occur in the documents. Long documents (reports, minutes) lose their rear part without `--window` — the switch is opt-in and has to be checked on your own stock.

## 7. Pitfalls

- No vector store for corpora up to several tens of thousands of sections (embeddings measurably unnecessary).
- Decision models are **not** rankers/answer gates (measured worse) — at most maintenance-lint candidates.
- Never write negative-test keywords ("Pinterest", "Snapchat" …) into indexed docs — afterwards they are "present" in the corpus and lexical abstention can no longer detect them.
- The index contains full text → `.wikitila/` stays in `.gitignore`. The same for `graphify-out/` (graph cache, raw answers with document text) — `init` adds both; run `init` once on an existing folder.
- Do not record stock and measurement figures (files, nodes, edges, catalog values) as fixed values in the target folder’s `AGENTS.md`/`CLAUDE.md` or in session notes: they age with every run. Instructions point to the live retrieval (`status`, `graphify-out/GRAPH_REPORT.md`).
- A changed index option (`max_chunk_chars`, `min_chunk_chars`, `max_extracted_chars`, `frontmatter_fields`) takes effect only with the next `build`, which then rebuilds in full; `check`, `status` and `doctor` report the change until then (`options_changed`, `INDEX_OPTIONEN`).
- Since 0.5.0 `check` exits 1 on drift (before: 0 and text only) — adjust scripts that expect 0.
- Hidden folders are not in the index since 0.5.0. A generator folder like `.wikitila-parts/` drops out of the index as „removed“ on the first `build`: create it visibly or add it to `[corpus] include_hidden`.
- Office files (`.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv`, `.rtf`) are indexed directly; `.pdf` only with `pip install pypdf`. Without pypdf, PDFs stay reported as „unextractable“ without disturbing the build; `check` shows no drift for them until the file changes or pypdf is installed.

## 8. Entry block for the vault (ready to paste)

Insert this block into `AGENTS.md` or `CLAUDE.md` of the target folder (only with the owner’s approval). It records for every session how to search and how to write — without it agents never see the conventions, and a vault loses search quality week by week.

```text
LLM-Wikitila — search and write duty in this folder
- Search: python3 wikitila.py --root . search "question" -k 5 --json   (under Windows: python or py -3)
  Before reliable answers: wikitila.py --root . check (exit 0 = current, exit 1 = build first).
- Answer contract: back every statement with file, heading and original passage.
  Status: belegt · widersprüchlich · belegt_gueltigkeit_unbestaetigt · nicht_belegt
  (nicht_belegt means "not reliably evidenced", never "does not exist").
  Do not trust belegt blindly: read unmatched_terms, top1_missing_terms and term_coverage;
  if a term is missing or the passage does not answer the question, explain the abstention yourself.
  score is a rank value, not a confidence.
- Writing: every new Markdown file starts with frontmatter: title and description as flat
  lines, description in quotes (an unquoted colon breaks YAML); recommended status, type, tags.
  After writing: wikitila.py --root . lint <file>.
- A document is superseded: set superseded_by in the frontmatter to its successor.
- Stock and graph figures (files, nodes, edges, communities) do not belong in this file —
  they age with every run. Live: wikitila.py --root . status and graphify-out/GRAPH_REPORT.md.
- Never: write negative-test keywords into indexed docs; write auto-generated answers back as
  new knowledge without review; commit .wikitila/ or graphify-out/.
```
