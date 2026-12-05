# Agentic Setup and Operations (English)

This file is the working guide for **AI agents** (Hermes, Claude, Cursor, etc.) that set up, use, or maintain LLM-Wikitila in a project. (German version: [docs/agentic-setup.de.md](agentic-setup.de.md).)

## 0. Universal bootstrap prompt — setup, Second-Brain transition & upgrades

**One** concise prompt works for all three scenarios — starting a fresh project folder (`greenfield`), transitioning an existing Second Brain / Obsidian / PARA / Karpathy-Wiki / AIOS / legacy `.sbs/` folder (`second_brain_migration`), or upgrading an existing LLM-Wikitila installation (`wikitila_upgrade`). Copy the block unchanged into Claude Code, Codex, Cursor, Hermes, or any other agent harness:

```text
Bring this folder onto the current LLM-Wikitila stack (fresh setup, Second-Brain transition, or version upgrade).
Source of truth: https://github.com/Agantila/LLM-Wikitila
Playbooks: skills/llm-wikitila/SKILL.md, skills/llm-wikitila/references/onboarding-and-upgrade.md,
           and skills/llm-wikitila/references/vault-entry-block.md.

Follow this exact order and NEVER write, overwrite, or delete anything before owner approval:
1. INSPECT (read-only): Ensure one versioned LLM-Wikitila copy is available (under Windows: python or py -3),
   then run `wikitila.py --root . inspect --json`. Report the detected mode (`greenfield`,
   `second_brain_migration`, or `wikitila_upgrade`), inventory, frontmatter sample, upgrade drift,
   and every `recommended_actions` item.
2. CLARIFY WITH OWNER: Ask every `ask_owner` decision from the playbook before writing — scope,
   `.graphifyignore`, `raw/`/`inbox/`/`archive/` split, mapping existing frontmatter `status` values
   into `[lint] status_values`, sensitive folders for `[privacy] local_only` / `cloud: deny`,
   `authority_register.json` candidates (ONLY the human owner sets `authority_confirmed: true`),
   legacy artifact handling (e.g. `.sbs/`, old RAG scripts), and permission to anchor/update the
   v0.7.0+ vault entry block in `AGENTS.md`/`CLAUDE.md`.
3. EXECUTE NON-DESTRUCTIVELY: Run `init` (idempotent, syncs `.gitignore` for `.wikitila/` + `graphify-out/`),
   apply approved `wikitila.toml` deviations, `build`, `manifest`, `check`, `doctor`, `lint --all`,
   `verify --all`, and `triage`. Optional knowledge graph only with explicit owner approval (`--dry-run` first;
   cloud backends only with explicit `--allow-cloud`).
4. ACCEPTANCE & REPORT: Validate with a split JSONL question catalog (`validate_catalog.py --split`,
   calibration vs. holdout; read the report hints — `ohne_signal` means the negative keywords are in
   the corpus — and the three `passages[0]` metrics; never write negative-test keywords into indexed
   docs; never write fixed stock or graph counts into `AGENTS.md`/`CLAUDE.md`). Deliver an
   evidence-per-line closing report.
```

> **Migrating from legacy `.sbs/` or upgrading from `0.5.x`/`0.6.x`?** The Universal Bootstrap Prompt above replaces the separate setup and upgrade prompts (ADR-020). Detailed per-mode checklists live in one single source of truth: [skills/llm-wikitila/references/onboarding-and-upgrade.md](../skills/llm-wikitila/references/onboarding-and-upgrade.md).

Tip: `coverage "question"` checks answer coverage up-front without ranking — useful when an agent classifies a question as unanswerable.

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
- **`passages[0]` is the evidence (ADR-003):** if the answer is not in the first passage, read the other passages of the same file before abstaining — the right file with the answer in another section is the common case. Chunks marked `context: true` are neighbor context (`passage_widen`), not hits — with `passage_widen` on, neighbors and up to three hit chunks appear in document order, so the evidence is the passage the hit's `heading` and `snippet` belong to — not simply the first passage without `context: true`.
- **List questions:** on "which X exist?" a navigation or index page on rank 1 is correct — its links are the evidence, the answer lives in the linked pages. `term_coverage` is structurally unreachable for navigation pages and not a ranking error.
- **Register lift without text hit (ADR-023):** a canonical file can be lifted by the register alone (`why` contains `kanonisch (Thema im Register)`, `trace.authority` names the triggering alias) — check that it actually answers the question before quoting it.
- **Fallback ladder on `nicht_belegt`:** (1) rephrase with words from the corpus — `unmatched_terms` names the missing ones, `coverage "question"` checks cheaply; (2) `rg -i "term"` for exact strings, including file types outside the index; (3) `graphify explain`/`graphify path` for related files. Inside `search` the graph only expands existing text hits (links and shared entities of the top hits); when the text finds nothing, the graph adds nothing — so it is a separate step, and it only yields **candidates**: the evidence is the passage in the opened file. `graphify query` is no file finder (R@10 0.25). (4) Otherwise abstain.
- **`score` is an RRF rank value** — never present it as confidence or a percentage.
- **No write-back** of auto-generated answers as new knowledge without human review.

## 4. Maintaining the authority register

- **Propose:** new entry with `authority_confirmed: false`, `note` with evidence (id, scope, canonical, owner).
- **Only the human owner** sets `authority_confirmed: true`, `verified_at`, `authority`, `supersedes`.
- Also update the file frontmatter (`supersedes`/`superseded_by`) on supersession.
- Check `stale_after` dates monthly.
- **Hygiene (ADR-014/ADR-023):** `id` and `scope` are word sets — any single question word lifts the canonical file, with or without a text hit. Keep `scope` precise and put intended trigger words into `aliases` (an entry there hits only when all its words are in the question). The lift is a floor on the RRF scale (`1/(rrf_k + rank + 1)`; rank 1 ≈ 0.0164 at `rrf_k = 60`) — do not raise `confirmed_boost` far above that top without measuring which Top-1 files it displaces (`--explain`).

## 5. Validation

- Create a question catalog (JSONL, schema: `docs/validation.en.md`), split it with `--split` into calibration and holdout, and measure with `python3 validate_catalog.py --root . --catalog <calibration> --explain` (file recall, passage presence, coverage/negatives, answer status; missed cases by class).
- For `passages[0]` the report carries three metrics (ADR-024): **Belegquote** (`passagen.top1_passage`), **Deckungsgrad** (`top1_deckung`, `deckung_unter_1`) and **Stabilität** (`knapp` — near-tie cases a different selection rule could flip). Read them together with passage presence; they are the basis for any later decision on a selection rule.
- `kind=coverage` asserts index inclusion (ADR-022): the expected file must be in the index; deliberate exclusions are reviewed with `manifest`.
- If a negative case returns `belegt`, check the corpus first: the report prints cases without abstention signal at full term coverage (`ohne_signal`) — that is the self-contamination signature. Only then touch thresholds.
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
- Never write negative-test keywords ("Pinterest", "Snapchat" …) into indexed docs — afterwards they are "present" in the corpus and lexical abstention can no longer detect them. Keep test notes and catalogs outside the scope (catalog `*.jsonl` files are outside the default scope; `.graphifyignore` excludes the rest).
- Quote local sources as `[[wikilink]]` or `[text](path)`. A bare `Quelle: <name>` is an external reference (hint `unattributed_quote`); a path-shaped token that does not resolve stays a violation (ADR-021).
- `.graphifyignore` supports comments: whole lines starting with `#` and inline comments after ` #` (a `#` without preceding whitespace stays part of the pattern).
- The index contains full text → `.wikitila/` stays in `.gitignore`. The same for `graphify-out/` (graph cache, raw answers with document text) — `init` adds both; run `init` once on an existing folder.
- Do not record stock and measurement figures (files, nodes, edges, catalog values) as fixed values in the target folder’s `AGENTS.md`/`CLAUDE.md` or in session notes: they age with every run. Instructions point to the live retrieval (`status`, `graphify-out/GRAPH_REPORT.md`).
- A changed index option (`max_chunk_chars`, `min_chunk_chars`, `max_extracted_chars`, `frontmatter_fields`) takes effect only with the next `build`, which then rebuilds in full; `check`, `status` and `doctor` report the change until then (`options_changed`, `INDEX_OPTIONEN`).
- Since 0.5.0 `check` exits 1 on drift (before: 0 and text only) — adjust scripts that expect 0.
- Hidden folders are not in the index since 0.5.0. A generator folder like `.wikitila-parts/` drops out of the index as „removed“ on the first `build`: create it visibly or add it to `[corpus] include_hidden`.
- Office files (`.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv`, `.rtf`) are indexed directly; `.pdf` only with `pip install pypdf`. Without pypdf, PDFs stay reported as „unextractable“ without disturbing the build; `check` shows no drift for them until the file changes or pypdf is installed.

## 8. Entry block for the vault (ready to paste)

Insert this block into `AGENTS.md` or `CLAUDE.md` of the target folder (only with the owner’s approval; canonical source: [skills/llm-wikitila/references/vault-entry-block.md](../skills/llm-wikitila/references/vault-entry-block.md)). It records for every session how to search, write, verify, and enforce privacy — without it agents never see the conventions, and a vault loses search quality week by week.

```text
LLM-Wikitila — search, write, verification, and privacy contract in this folder
- Search: python3 wikitila.py --root . search "question" -k 5 --json   (under Windows: python or py -3)
  Before reliable answers: wikitila.py --root . check (exit 0 = current, exit 1 = build first; or search --refresh).
- Answer contract: back every statement with file, heading, and original passage.
  Status: belegt · widersprüchlich · belegt_gueltigkeit_unbestaetigt · nicht_belegt
  (nicht_belegt means "not reliably evidenced", never "does not exist").
  Do not trust belegt blindly: read unmatched_terms, top1_missing_terms, and term_coverage;
  if a term is missing or the passage does not answer the question, explain the abstention yourself.
  score is an RRF rank value, not a confidence.
  The evidence is the passage the hit's heading and snippet belong to (ADR-003): passages[0] by default;
  with passage_widen it can sit further down and is never a context: true chunk. If the answer is not
  in it, read the other passages of the same file before abstaining.
  List questions ("which X exist?"): a navigation/index Top-1 is correct — its links are the evidence;
  term_coverage is meaningless for navigation pages.
  A canonical file can be lifted by the register without a text hit (why: "kanonisch (Thema im Register)"):
  check that it actually answers the question.
  Fallback on nicht_belegt, in this order: rephrase with corpus words (unmatched_terms names the missing
  ones; wikitila.py --root . coverage "question" checks cheaply), then rg -i "term" for exact strings, then
  graphify explain "X" / graphify path "A" "B" for related files — the graph only yields candidates, the
  evidence is the passage in the opened file; otherwise abstain. The graph never counts as evidence.
- Write & intake gate: every new Markdown file starts with frontmatter (`title` and quoted `description`
  as flat lines; recommended `status`, `type`, `tags`). Before adopting a new or edited note, run:
  wikitila.py --root . preflight <file>   (checks lint + verify links/quotes/numbers + FTS5/register conflicts).
  Quote local sources as [[wikilink]] or [text](path); a bare `Quelle: <name>` counts as an external
  reference (hint) unless it looks like a path.
- Maintenance & human queue: periodically run wikitila.py --root . verify --all and
  wikitila.py --root . triage (expired stale_after, unconfirmed register proposals, conflicts, unreadable sources).
  Only the human owner sets authority_confirmed: true.
- Supersession: when a document is superseded, set `superseded_by` in frontmatter to its successor.
- Cloud & privacy boundary: mark sensitive files with `cloud: deny` in frontmatter or add folders to
  [privacy] local_only in wikitila.toml. Never pass --allow-cloud without explicit owner approval.
- Stock and graph figures (files, nodes, edges, communities, catalog scores) do not belong in this file —
  they age with every run. Retrieve live: wikitila.py --root . status and graphify-out/GRAPH_REPORT.md.
- Never: write negative-test keywords into indexed docs; write auto-generated answers back as
  new knowledge without human review; commit .wikitila/ or graphify-out/.
```
