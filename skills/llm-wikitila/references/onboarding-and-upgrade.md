# Universal Onboarding, Second-Brain Transition & Upgrade Playbook

Single source of truth for agents bringing any folder onto the LLM-Wikitila stack (`v0.7.0+`) — whether starting fresh (`greenfield`), transitioning an existing Second Brain (`second_brain_migration`), or upgrading an existing Wikitila installation (`wikitila_upgrade`).

## Phase 0 — Deterministic Read-Only Inventory (NEVER write or delete first)

Run the read-only inspector first:

```bash
python3 wikitila.py --root <folder> inspect --json
```
*(Under Windows: `python` or `py -3`, paths as `C:/…`.)*

Report the detected `mode`, runtime capabilities (`fts5_available`, `pypdf_available`, `cloud_drive`), file inventory (`in_scope_by_ext`, `hidden_indexable_dirs`, `legacy_office_count`, `html_count`), Second-Brain signals (`obsidian`, `legacy_sbs`, `notable_dirs`, `frontmatter_sample`), Wikitila upgrade signals (`index_format`, `options_changed`, `register_note_unused_count`, `gitignore_missing`, `entry_block_status`), and every item in `recommended_actions` to the owner before modifying anything.

---

## Phase 1 — Owner Decision Gate (ASK before writing)

### A. Decisions for ALL modes
1. **Root & Scope:** Confirm canonical vault root, file extensions (default `.md`, `.txt`, stdlib Office `.docx`/`.xlsx`/`.pptx`/`.odt`/`.ods`/`.odp`/`.csv`/`.tsv`/`.rtf`; optional `.pdf` via `pip install pypdf`; opt-in `.html`/`.htm`), exclusions for `.graphifyignore` (`node_modules`, third-party code, copies, build outputs; comments are supported — whole lines starting with `#` and inline comments after ` #`), and whether any hidden folder truly belongs in `[corpus] include_hidden` (deleted notes in `.trash/` must stay excluded).
2. **Cloud Drive Sync:** If `cloud_drive` is set, confirm `.wikitila/` is excluded from cloud sync and local placeholders are downloaded before `build`.
3. **Privacy & Cloud Boundary (ADR-019):**
   - Review `notable_dirs.sensitive_candidates` with the owner: which folders belong in `[privacy] local_only` (or file frontmatter `cloud: deny`)?
   - Decide whether `[privacy] mask_contacts = true` (opt-in, ADR-016) is wanted alongside default `mask_secrets = true`.
   - Never enable `[privacy] allow_cloud_endpoints` or pass `--allow-cloud` without explicit owner approval.
4. **Authority Register:** Identify authoritative files (prices, decisions, KPIs, specs), superseded files (`supersedes`/`superseded_by`), and time-dependent facts (`stale_after`). Remember: **only the human owner sets `authority_confirmed: true`**. Hygiene (ADR-014/ADR-023): `id` and `scope` are word sets — any single question word lifts the canonical file, with or without a text hit. Keep `scope` precise, put intended trigger words into `aliases` (an entry there hits only when all its words are in the question), and do not raise `confirmed_boost` far above the RRF top (rank 1 ≈ 0.0164 at `rrf_k = 60`) without checking with `--explain` which Top-1 files it displaces.
5. **Vault Entry Block:** Ask permission to anchor/update the canonical LLM-Wikitila contract in `AGENTS.md` or `CLAUDE.md` using [vault-entry-block.md](vault-entry-block.md).

### B. Extra decisions for `second_brain_migration` (Obsidian, PARA, Karpathy-Wiki, AIOS, legacy `.sbs/`)
1. **Raw / Inbox / Archive vs. Canonical Wiki:** Do not permanently index huge raw dumps (`raw/`, `inbox/`, `archive/`). Exclude them in `.graphifyignore` and, if occasional search is needed, configure a separate on-demand bridge config (`docs/operations.en.md`: single-index operation with an on-demand bridge).
2. **Preserve Existing Taxonomy (no destructive mass-editing):**
   - Map `frontmatter_sample.observed_status_values` into `[lint] status_values` in `wikitila.toml` rather than mass-rewriting existing notes.
   - Set `[lint] require_since` if only new/edited notes should enforce required fields immediately while older notes are triaged over time.
   - Decide whether to opt into `[index] frontmatter_fields = ["tags", "type"]` (ADR-017, measure on the vault's own catalog first).
3. **Existing Tooling & Legacy Layers:**
   - Inventory existing search/RAG/vector scripts, hooks, cron jobs, Obsidian templates, or legacy `.sbs/` / `sbs_search.py` / `SBS_*` env vars.
   - Switch references to `wikitila.py` / `WIKITILA_*`; archive or remove old `.sbs/` or vector artifacts **only after explicit owner approval**.

### C. Extra decisions for `wikitila_upgrade` (e.g. `0.5.x`/`0.6.x → 0.7.x+`)
1. **Tool Clone & Backups:**
   - Check `git status` and `git log origin/main..HEAD` in the tool clone so local unpushed fixes are not lost; keep one versioned tool copy.
   - Back up `graphify-out/graph.json` before any graph rebuild. If `graph_legacy_cache` is `true`, run `wikitila_graph.py migrate-cache --write`.
2. **Index Format & Options Fingerprint (ADR-006, ADR-015):**
   - If `format_current` is `false` or `options_changed` is non-empty, inform the owner that the next `build` performs a one-time full rebuild; afterwards builds are incremental again.
   - Check `removed` in the build report: hidden folders have been excluded since `0.5.0`; `unextractable` lists PDFs without `pypdf` or encrypted/damaged Office files separately from `unreadable` I/O errors.
3. **Register Alias Migration (ADR-014):**
   - If `register_note_unused_count > 0` (`doctor` code `REGISTER_NOTE_OHNE_WIRKUNG`), review words that only appeared in `note` and move intended search triggers into `aliases`.
   - Measure before/after on the vault's own catalog using `[authority] alias_match = "teilstring"` as a temporary A/B comparison if needed.
4. **Adopt `v0.7.0` / ADR-019 Gates:**
   - Enable write-side checks (`preflight <file>` for new notes, `verify --all` for links/verbatim blockquotes/numbers, `triage` for expired `stale_after` and unconfirmed proposals, `search --refresh` for on-demand refresh).
   - Refresh `.gitignore` via idempotent `init` (adds both `.wikitila/` and `graphify-out/`).
   - Update `AGENTS.md`/`CLAUDE.md` if `entry_block_status` is `outdated` (with owner approval).

---

## Phase 2 — Non-Destructive Execution

```bash
# 1. Idempotent setup / .gitignore sync (creates only missing config/register)
python3 wikitila.py --root <folder> init

# 2. Apply owner-approved wikitila.toml deviations & .graphifyignore, then build
python3 wikitila.py --root <folder> build

# 3. Verify coverage, consistency, health, write-side evidence, and open decisions
python3 wikitila.py --root <folder> manifest
python3 wikitila.py --root <folder> check          # exit 0 = current, exit 1 = drift
python3 wikitila.py --root <folder> doctor         # exit 0 = no BEFUND; review all hints
python3 wikitila.py --root <folder> lint --all     # target/actual frontmatter report
python3 wikitila.py --root <folder> verify --all   # links, verbatim quotes, numbers/dates/versions
python3 wikitila.py --root <folder> triage         # human decision queue (stale/unconfirmed/conflicts)
```

---

## Phase 3 — Acceptance, Optional Graph & Final Evidence Report

1. **Question Catalog (never test on a real vault with repo fixtures; never write negative-test keywords into indexed docs):**
   - Create or reuse a ~50-case JSONL catalog (`positive` / `authority` / `coverage` / `negative`, including at least one case reachable via `description` or `status`).
   - Split cleanly before tuning:
     ```bash
     python3 validate_catalog.py --catalog <catalog.jsonl> --split --out-dir <folder>
     python3 validate_catalog.py --root <folder> --catalog <calibration.jsonl> --explain
     ```
   - Only enable `[rank] abstain_min_len` / `abstain_max_coverage` after `--sweep-gate` on calibration and confirmation on holdout.
   - Read the `passages[0]` metrics (ADR-024): Belegquote (`passagen.top1_passage`), Deckungsgrad (`top1_deckung`, `deckung_unter_1`) and Stabilität (`knapp` — near-tie cases a different selection rule could flip). Together with passage presence they are the basis for any later decision on a selection rule.
   - `kind=coverage` asserts index inclusion (ADR-022): the expected file must be in the index; deliberate exclusions are reviewed with `manifest`.
   - If a negative case returns `belegt`, check the corpus first: the report prints `ohne_signal` cases (no abstention signal at full term coverage) — the self-contamination signature. Thresholds second.
2. **Knowledge Graph (optional, navigation only — never an evidence source):**
   - Only with explicit owner approval; run `wikitila_graph.py run --dry-run` first and state estimated runtime (≈0.3 docs/s with Ollama).
   - Cloud OpenAI-compatible backends require explicit `--allow-cloud` (outbound text is masked, `local_only` / `cloud: deny` files are skipped, metadata logged to `graphify-out/wikitila_cloud_audit.jsonl`).
   - After `wikitila_graph.py run` + `build` + `wikitila.py build`, prove with `status` (`entity_assignments > 0`), `wikitila_graph.py stats`, and `wikitila_graph.py verify`.
3. **Final Report (evidence per line — never write fixed counts into target `AGENTS.md`/`CLAUDE.md`):**
   - Mode & tool: `mode`, Wikitila version, platform, `doctor` result (findings/hints)
   - Index: files, chunks, `check` exit code, `lint --all`, `verify --all`, `triage` open items
   - Privacy & Authority: `local_only` rules, confirmed vs. proposed register entries, stale items
   - Graph (if built): backend, documents, entity assignments, `verify` summary
   - Acceptance: R@10, MRR, passage presence, answer status, negatives against vault targets
   - Open owner decisions (e.g. `authority_confirmed: true`, legacy artifact archival)
