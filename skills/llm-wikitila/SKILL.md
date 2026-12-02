---
name: llm-wikitila
description: Use when setting up or operating LLM-Wikitila search and graph on any project folder.
license: MIT
---

# LLM-Wikitila: fast, evidence-backed search and local graph

Tools: `wikitila.py` (inspect/init/build/search/coverage/status/manifest/check/lint/verify/triage/preflight/doctor/eval/embed), `wikitila_extract.py` (stdlib Office extraction: `.docx`/`.xlsx`/`.pptx`/`.odt`/`.ods`/`.odp`/`.csv`/`.tsv`/`.rtf`, opt-in `.html`/`.htm`, optional `.pdf` via `pypdf`), `wikitila_verify.py` (stdlib quote/number/link verification, human triage queue, single-intake preflight gate), `wikitila_graph.py` (Graphify extraction with `<document>` fencing, Ollama or OpenAI-compatible, `--window` for long documents, `migrate-cache`, `--consolidate`, and model-free `stats`/`verify`), `validate_catalog.py` (validation, split, sweep). Docs: `docs/` (English + German). Playbooks: `references/onboarding-and-upgrade.md` (greenfield, Second-Brain transition, Wikitila upgrade), `references/vault-entry-block.md` (canonical target-vault contract), `references/catalog-validation.md`.

## When to load

- A folder/vault should become searchable (greenfield setup, transitioning an existing Second Brain/Obsidian/PARA/AIOS folder, or upgrading an existing Wikitila installation).
- Graphify should run locally with Ollama instead of cloud subagents.
- Someone asks whether a vector store is needed.

## Workflow, in this order

0. **Inspect before touching anything (ADR-020).** Run `python3 wikitila.py --root <folder> inspect --json` (strictly read-only). It classifies `greenfield`, `second_brain_migration`, or `wikitila_upgrade` and lists inventory, frontmatter status values, sensitive-folder candidates, and upgrade drift. Follow `references/onboarding-and-upgrade.md` for the detected mode and clarify all `ask_owner` decisions before writing. Before any graph run over 5 minutes, state the duration, benefit, and expected gain (≈0.3 documents/s) and make clear: search works without the graph.
1. Create/extend `.graphifyignore` before building anything (third-party code, copies, `node_modules`, `*.js`, large `raw/`/`archive/` dumps).
2. `./install.sh <target-folder>` or `wikitila.py --root <folder> init` (idempotent; under Windows `wikitila.cmd`; updates `.gitignore` for `.wikitila/` and `graphify-out/`), then test `search`. Hidden folders are outside the index by default — ask whether a hidden generator folder must stay searchable (`[corpus] include_hidden`) or should move to a visible place. Anchor `references/vault-entry-block.md` in the target folder's `AGENTS.md`/`CLAUDE.md` only with owner approval.
3. Fill `authority_register.json` — only then do `kanonisch`/`überholt durch`/`veraltet` take effect (only the human owner sets `authority_confirmed: true`). Run `preflight <file>` on new/edited notes, `verify --all` for links/quotes/numbers, and `triage` for the compact human decision queue.
4. Graph (optional): `wikitila_graph.py run --model maternion/ling-3.0-tiny:8b --workers 2` (exits 1 if documents failed — the first cause is printed, details in `graphify-out/wikitila_run.log` and `wikitila_run_summary.json`, raw answers of failed documents in `graphify-out/wikitila_fehlgeschlagen.jsonl`), then `build`, then `wikitila.py build`. Prove it: `status` shows entity assignments > 0 and no graph note; `wikitila_graph.py stats` gives the graph figures; `wikitila_graph.py verify` checks the cached entities and relations against the documents (`supported`/`unsupported`/`absent`) — many `absent` means the wrong model or too small windows. After an upgrade from an older cache (backslash paths, `concept` nodes): `wikitila_graph.py migrate-cache` reports, `--write` rewrites; then `build` again. Long documents (reports, minutes) lose their rear part without `run --window` (opt-in, one call per window; verify on the stock first).
   Without a GPU: `--backend openai --url <base-url> --model <model>` — only with the owner’s explicit approval via `--allow-cloud` (the head of every document leaves the machine; with `--window` the whole document). Use `--dry-run` to show the plan first; switch reasoning off with `--extra-json` (provider-specific field — `{"thinking": {"type": "disabled"}}` is one example, check with `--limit 1`; table in `docs/operations.en.md`).
5. **Acceptance via a self-authored catalog** (JSONL, ~50 cases), split with `validate_catalog.py --split` into calibration and holdout, measured on the calibration part with `--explain`. Targets belong to the vault: first measurement = baseline, gate with `--min-r10`/`--min-mrr`. Schema and procedure: `references/catalog-validation.md`.
6. Finish with `doctor`: no `BEFUND` (exit 0). Read the notes — hidden files, register paths, graph divergence.

## Lessons (measured)

- **No vector store as a service** for corpora up to several tens of thousands of sections: 26,000 vectors = 80 MB, brute force 25 ms. Embedding is optional and off.
- **Small models mis-assign relation types:** entities are usable; relations only as `related_to`, `INFERRED`, 0.5.
- **Exit code 2 means operator error, not an answer:** missing/empty index, broken `wikitila.toml`, a question without search terms (empty or stop words only). Run `build` / fix the file / rephrase; never report `nicht_belegt` in that case. Register problems arrive as `warnings` — mention them, canonical/superseded flags may be missing.
- **Ollama processes requests sequentially:** more than 2 workers speed nothing up. `think: false` + JSON schema (`format`).
- **`belegt` means "a hit matches one term", not "the question is answered":** search joins terms with OR and finds something for almost every question (10 of 10 negatives in a partner vault). Read `unmatched_terms`, `top1_missing_terms`, `term_coverage`. The opt-in gate rule (`[rank] abstain_min_len`) changes that only after measurement: `--sweep-gate` on calibration, confirm on holdout. Length 5 produced a false abstention on the demo corpus; length 7 none.
- **`check` exits 1 on drift since 0.5.0** (before: 0 and text only). `check --json` has the lists. Scripts that expect 0 need `|| true`.
- **Register aliases are word matches (0.7.0, ADR-014):** `id`, `scope` and `aliases` lift the canonical file when the question contains one of their words; `note` never does, substrings never do. An entry whose topic is searched with other words needs `aliases`. `doctor` (`REGISTER_NOTE_OHNE_WIRKUNG`) says which `note` words stopped taking effect.
- **Changed index options need a full rebuild (0.7.0, ADR-015):** `[index] max_chunk_chars`/`min_chunk_chars`, `[corpus] max_extracted_chars`, `[index] frontmatter_fields` are fingerprinted in the index; a change shows up as `options_changed` (`check`, `status`) and `INDEX_OPTIONEN` (`doctor`) until `build` rebuilt in full. For a measurement with other options use `WIKITILA_CONFIG` with an own `[index] db`.
- **Stock and measurement figures are retrieved live, never written as fixed values** into `AGENTS.md`/`CLAUDE.md` of a target folder or into docs: `status`, `status --json`, `wikitila_graph.py stats`, `graphify-out/GRAPH_REPORT.md`.
- **`graphify-out/` is local like `.wikitila/`:** cache, logs and backed-up raw answers contain document text; `init` adds both to the `.gitignore` (existing folders: run `init` once).
- **Thresholds chosen on the measured catalog prove nothing:** the partner’s gate thresholds were picked on the same 74 cases they were measured on (4 of 10 negatives, 0 false abstentions — an upper bound). Split first.
- **Reasoning models deliver no JSON:** the token budget goes into reasoning. Switch it off (`--extra-json`); observed in a partner installation: empty answers without, 0 errors on 740 documents with `thinking: disabled` (one provider, one run).
- **A read error is not a deletion:** unreadable files keep their last index state and are reported (`unreadable`, warning in `search`); fix the cause, then `build`.
- **Cloud backend = data leaves the machine (ADR-009, ADR-019).** Never pass `--allow-cloud` or `[privacy] allow_cloud_endpoints = true` without the owner’s explicit approval. Remote calls (`wikitila_graph.py`, `[embedding]`, `[decision]`) mask content via `ausgabe_maskierung`, skip `[privacy] local_only` / frontmatter `cloud: deny` files, and log transfer metadata (never document text) to `graphify-out/wikitila_cloud_audit.jsonl`.
- **Write-side verification & single-intake gate (ADR-019):** Run `wikitila.py preflight <file>` before adopting a new wiki note (`lint` + `verify` for broken links, verbatim quotes against original sources including Office/PDF, and number/date/version fidelity + FTS5/authority conflict check). Run `wikitila.py triage` for the compact human decision queue (expired `stale_after`, unconfirmed register entries, authority conflicts, unreadable/unextractable sources). Use `search --refresh` when an immediate incremental update before searching is needed.
- **Graphify skips files with `token`/`secret`/`password`/`credential` in the name.** Where sensitive material must stay findable, replace the check (see `wikitila_graph.py`).
- **`graph.json` is overwritten on build:** back it up first.
- **Graphify stores edges undirected:** check both directions on import.
- **Document IDs from shortened paths collide:** ID = shortened path + hash.
- **Failed documents (≈0.5%) need a second pass:** `run` exits 1 when documents failed and prints the first cause (`FERTIG n ok, m fehlgeschlagen, … — erste Ursache: …`); rerun it — the cache makes runs resumable and takes only files without cache. For stubborn ones: larger `WIKITILA_NUM_PREDICT` (1600) and `WIKITILA_NUM_CTX` (8192), 1 worker.
- **`graphify query` is not a file finder** (MRR 0.07): it returns subgraphs as context. For "where does it say that" use `wikitila.py search`; for connections use `graphify path`/`explain`.
- **File recall is not answer quality:** measure passages, authority, and abstention separately (`validate_catalog.py`).
- **`score` is RRF, not confidence.**
- **"Nothing found" ≠ "nothing exists":** status `nicht_belegt`, never "does not exist".
- **New own docs skew the catalog** (BM25 −0.03 MRR): only compare on the same corpus state. Never write negative-test keywords into indexed docs.
- **Eval with a decision model can hide regressions:** identical numbers mean HTTP errors + fallback. Check the error counters.
