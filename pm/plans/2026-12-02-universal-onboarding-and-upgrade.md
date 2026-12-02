# Plan: Universal Onboarding, Second-Brain Transition & Upgrade Architecture

**Date:** 2026-12-02 · **Backlog:** B-085, B-086, B-087, B-088 · **Status:** ✅ implemented (`E1–E5` approved) · **Branch:** `feat/universal-onboarding-and-upgrade` · **ADR:** [ADR-020](../adr/ADR-020-universal-onboarding-and-upgrade.md) (accepted)

## Goal

Replace the fragmented, `.sbs/`-centric setup/upgrade prose prompts with a **generic, deterministic three-layer onboarding and upgrade system** that cleanly handles:

1. **Greenfield setup** (new project/docs folder),
2. **Second-Brain transition** (migrating any existing Obsidian/PARA/Karpathy-Wiki/AIOS/legacy-`.sbs/` working folder onto the full LLM-Wikitila `v0.7.0+` stack without destroying existing workflows), and
3. **Wikitila version upgrades** (e.g. `0.5.x`/`0.6.x → 0.7.x+`, catching `INDEX_FORMAT` jumps, `meta.processing` options drift, `REGISTER_NOTE_OHNE_WIRKUNG`, `.gitignore` gaps, and outdated vault `AGENTS.md`/`CLAUDE.md` entry blocks).

**Acceptance criteria:**
- `python3 wikitila.py --root <dir> inspect --json` deterministically classifies `greenfield`, `second_brain_migration`, and `wikitila_upgrade` strictly read-only (zero files created/modified, exit `0`, JSON keys locked in `TestJsonContract`, all text masked via `ausgabe_maskierung`).
- `skills/llm-wikitila/` is the single source of truth (`SKILL.md` + `references/onboarding-and-upgrade.md` + `references/vault-entry-block.md`) covering all `v0.7.0` / ADR-019 capabilities (`preflight`, `verify`, `triage`, `search --refresh`, `stale_after`, `local_only`/`cloud: deny`, `mask_contacts`, `.html` opt-in, `REGISTER_NOTE_OHNE_WIRKUNG`).
- `docs/agentic-setup.{en,de}.md` and `README.md` provide **one concise Universal Bootstrap Prompt** (~20 lines) and an up-to-date `v0.7.0+` vault entry block.
- Automated guardian test `test_onboarding_und_entry_block_synchron` prevents future drift between `SKILL.md`, `references/vault-entry-block.md`, and `docs/agentic-setup.{en,de}.md`.
- All six quality gates (`bash tools/gates.sh`) pass cleanly on Linux and Windows (including `LC_ALL=C` and `test_doku_ohne_feste_messwerte`).

## Context

Verified against live code (`main` at `ae3a1fd`, `v0.7.0`):
- `wikitila.py:2225-2285` (`cmd_init`): idempotent installer, prints outdated next steps (`lint --all`, German doc links, no `preflight`/`verify`/`triage`).
- `wikitila.py:2307-2525` (`doctor_befunde`, `cmd_doctor`): post-install health gate (returns exit `1` on `INDEX_FEHLT`). Does not survey pre-install Second-Brain structure or detect outdated vault entry blocks.
- `docs/agentic-setup.{en,de}.md`: `§0` (Setup prompt) and `§0b` (Upgrade prompt) duplicate ~120 lines of prose; `§0b` focuses on legacy `.sbs/` and omits `v0.7.0` / ADR-019 features; `§8` (Vault entry block) still instructs only `lint <file>`.
- `test_wikitila.py`: `JSON_KEYS` enforces exact JSON output contracts per subcommand; `test_doku_ohne_feste_messwerte` guards `docs/agentic-setup.{de,en}.md` (`"Bestands- und Graph-Zahlen"` / `"Stock and graph figures"` and `"graphify-out/"` under `Nie:`/`Never:`).
- Standing constraints (ADR-001, `AGENTS.md §3 & §6`): pure Python ≥ 3.11 stdlib runtime; no model in runtime path; English-first repository language (keep existing `README.de.md` & `docs/*.de.md` synchronized); never test on a real vault.

## Specification

### WP 1 — Deterministic Read-Only Folder Inspector (`wikitila.py inspect`, B-085)

**CLI interface:**
```bash
python3 wikitila.py --root <folder> inspect [--json] [--sample-limit 500]
```
- **Read-only guarantee:** Never creates `.wikitila/`, `wikitila.toml`, `authority_register.json`, or `.gitignore`. Works even when `wikitila.toml` does not exist yet (falls back to `DEFAULTS`). If `wikitila.toml` exists and is syntactically invalid TOML, raises `WikitilaError` (exit `2`) cleanly.
- **Exit code:** `0` on successful inspection; `2` on invalid `--root` (missing/not a directory) or broken `wikitila.toml`.
- **Mode classification (deterministic precedence):**
  1. `wikitila_upgrade`: `(root / cfg["index"]["db"]).exists()` OR `(root / "wikitila.toml").exists()` OR `(root / "authority_register.json").exists()`.
  2. `second_brain_migration`: not `wikitila_upgrade` AND any of:
     - legacy `.sbs/` or `sbs_search.py` present, OR
     - `.obsidian/` directory present, OR
     - existing `AGENTS.md` or `CLAUDE.md` present, OR
     - ≥ 1 notable Second-Brain directory (`raw`, `inbox`, `archive`, `archiv`, `wiki`, `notes`, `notizen`, `daily`, `areas`, `projects`, `resources`, `templates`, `vorlagen`), OR
     - ≥ 5 in-scope Markdown/Office files.
  3. `greenfield`: all other folders (empty or minimal new directory).
- **Exact JSON schema (`JSON_KEYS["inspect"]`):**
  - `mode`: `"greenfield" | "second_brain_migration" | "wikitila_upgrade"`
  - `root`: POSIX-normalized display path (masked via `ausgabe_maskierung`)
  - `platform`: `sys.platform`
  - `python`: `"X.Y.Z"`
  - `fts5_available`: `bool`
  - `pypdf_available`: `bool` (`EX.pdf_verfuegbar()`)
  - `is_git_repo`: `bool` (`(root / ".git").exists()`)
  - `cloud_drive`: `str | None` (reuses existing `CLOUD_LAUFWERKE` check)
  - `wikitila`: `{config_exists, register_exists, register_entries, register_confirmed, register_stale, register_note_unused_count, index_exists, index_format, format_current, options_changed, gitignore_missing, graph_exists, graph_legacy_cache}`
  - `second_brain_signals`: `{obsidian, legacy_sbs, entry_files, entry_block_status, notable_dirs, frontmatter_sample}`
    - `entry_block_status`: `"missing"` (no `AGENTS.md`/`CLAUDE.md` mentions `wikitila.py`), `"outdated"` (mentions `wikitila.py` but lacks `preflight` or `verify` or `triage`), `"current"` (mentions `wikitila.py` + `preflight` + `verify` + `triage`).
    - `notable_dirs`: `{raw: [...], archive: [...], inbox: [...], sensitive_candidates: [...]}` (top-level / 2-level folder name match only — e.g. `private`, `privat`, `finance`, `finanzen`, `hr`, `legal`, `vertraege`, `contracts`, `steuer`, `tax`, `health`, `gesundheit`, `credentials`, `secrets` → proposed for `[privacy] local_only`, never read or leaked).
    - `frontmatter_sample`: bounded scan of up to `--sample-limit` (default `500`) Markdown files, reading at most the first `4096` bytes per file, respecting symlinks (ADR-004) and `.graphifyignore`: `{scanned_md, with_frontmatter, missing_required, observed_status_values, observed_keys}` (values sorted & capped at 30 items, masked via `ausgabe_maskierung`).
  - `inventory`: `{in_scope_by_ext, hidden_indexable_dirs, legacy_office_count, html_count}`
  - `recommended_actions`: list of `{code, priority, summary}` with `priority` ∈ `{"required", "ask_owner", "optional"}` (e.g. `INIT_WIKITILA`, `ADD_GITIGNORE`, `REBUILD_INDEX_FORMAT`, `REBUILD_OPTIONS_CHANGED`, `MIGRATE_REGISTER_ALIASES`, `UPDATE_ENTRY_BLOCK`, `MAP_STATUS_VALUES`, `REVIEW_RAW_ARCHIVE_SCOPE`, `REVIEW_LOCAL_ONLY`, `MIGRATE_LEGACY_SBS`, `INSTALL_PYPDF`, `MIGRATE_GRAPH_CACHE`, `RUN_TRIAGE`).
- **Performance guard:** Single `os.walk` pass + bounded 4 KB header reads on ≤ 500 `.md` files → sub-second even on 10,000-file corpora. Never loads full Office/PDF bodies.
- **Masking:** All string outputs in both text and `--json` pass through `ausgabe_maskierung(cfg)` (tested in `test_maskierung_alle_befehle`).

### WP 2 — Optional Non-Blocking `doctor` Hint + `cmd_init` Polish (B-086)

- In `doctor_befunde` (`wikitila.py:2307+`): add one non-blocking `hinweis` (`level="hinweis"`, never changes exit code!):
  - Code: `ENTRY_BLOCK_VERALTET` — emitted only if `AGENTS.md` or `CLAUDE.md` in `root` already references `wikitila.py` **and** lacks `preflight` or `verify` or `triage`.
  - Hint: points to `skills/llm-wikitila/references/vault-entry-block.md` (with owner approval).
- In `cmd_init` (`wikitila.py:2277-2285`): update printed next steps to English-neutral/current `v0.7.0` commands (`search`, `preflight`/`verify --all`, `triage`, `doctor`, `docs/authority-register.en.md`), keeping `init --json` keys 100% backward-compatible.

### WP 3 — Skill as Single Source of Truth (`skills/llm-wikitila/`, B-087)

1. **Create `skills/llm-wikitila/references/onboarding-and-upgrade.md`** (English):
   - **Step 0 — Deterministic Inventory:** Run `wikitila.py --root <folder> inspect --json` (read-only). Report detected `mode` and key findings before touching a single file.
   - **Step 1 — Owner Decision Gate (by mode, ASK before writing):**
     - *All modes:* root folder, file types (Office stdlib, optional `pypdf`, opt-in `.html`), exclusions (`.graphifyignore`), hidden folders, cloud-drive `.wikitila/` sync exclusion, sensitive folders (`[privacy] local_only` / `cloud: deny`, optional `mask_contacts`), initial authority candidates (owner-only `authority_confirmed: true`).
     - *Mode `second_brain_migration` extras:*
       - Raw/inbox/archive vs. canonical wiki separation (avoid indexing huge `raw/` dumps permanently → single-index + on-demand bridge from `docs/operations.en.md`).
       - Preserve existing Second-Brain taxonomy: map `observed_status_values` into `[lint] status_values` and decide whether `tags`/`type` belong in `[index] frontmatter_fields` (no destructive mass-editing of existing notes).
       - Legacy tooling inventory (`.sbs/`, Obsidian plugins, custom RAG/vector/cron scripts): keep, bridge, or retire only with explicit owner approval.
     - *Mode `wikitila_upgrade` extras:*
       - Check local tool-clone diffs (`git status`, `git log origin/main..HEAD`), consolidate duplicate tool copies.
       - Back up `graphify-out/graph.json` before rebuild; run `wikitila_graph.py migrate-cache` if `graph_legacy_cache == true`.
       - Handle `INDEX_FORMAT` / `meta.processing` full rebuild and `REGISTER_NOTE_OHNE_WIRKUNG` → move needed trigger words into `aliases`, run A/B comparison with `[authority] alias_match = "teilstring"` on the catalog before locking in.
       - Adopt `preflight`, `verify --all`, `triage`, `search --refresh`, and refresh `AGENTS.md`/`CLAUDE.md` entry block (only with owner approval).
   - **Step 2 — Non-Destructive Execution:** `init` (idempotent, updates `.gitignore` for `.wikitila/` + `graphify-out/`), minimal `wikitila.toml`, `.graphifyignore`, `authority_register.json` (unconfirmed proposals unless owner confirms), `build`, `manifest`, `check`, `doctor`, `lint --all`, `verify --all`, `triage`.
   - **Step 3 — Acceptance & Live Proof:** ~50-case JSONL catalog split (`--split`), calibration + holdout, opt-in answer-gate sweep (`--sweep-gate`), optional graph (`--dry-run` first, explicit `--allow-cloud` for non-localhost), structured final evidence report.
2. **Create `skills/llm-wikitila/references/vault-entry-block.md`** (English):
   - Canonical copy-ready block for target vaults (`AGENTS.md`/`CLAUDE.md`) covering:
     - `search` (`--json`, `--refresh` when needed) + `check` before reliable answers
     - 4-status answer contract (`belegt`, `widersprüchlich`, `belegt_gueltigkeit_unbestaetigt`, `nicht_belegt`), abstention signals (`unmatched_terms`, `top1_missing_terms`, `term_coverage`), `score` ≠ confidence
     - Write gate: flat `title` + quoted `description` frontmatter, then `wikitila.py --root . preflight <file>` (and periodic `verify --all` + `triage`)
     - Supersession via `superseded_by`
     - Privacy boundary: mark sensitive files `cloud: deny` (or `[privacy] local_only`), never pass `--allow-cloud` without owner approval
     - Live figures rule (never write fixed stock/graph/catalog counts into `AGENTS.md`/`CLAUDE.md`; retrieve live via `status` and `graphify-out/GRAPH_REPORT.md`)
     - Never-list (no negative-test keywords in indexed docs; no unreviewed AI write-back; never commit `.wikitila/` or `graphify-out/`).
3. **Update `skills/llm-wikitila/SKILL.md`:**
   - Start Workflow Step 0 with `wikitila.py --root <folder> inspect --json` and link cleanly to `references/onboarding-and-upgrade.md` and `references/vault-entry-block.md`.

### WP 4 — One Universal Bootstrap Prompt in Docs & README + Drift Test (B-088)

1. **`docs/agentic-setup.en.md` & `docs/agentic-setup.de.md`:**
   - Replace `§0 Setup prompt` + `§0b Upgrade prompt` (currently ~120 lines of duplicated prose) with **one concise Universal Bootstrap Prompt (`§0`)** (~20 lines) that explicitly handles **new setup, Second-Brain transition, and version upgrades** by running `wikitila.py --root . inspect --json` first and following `skills/llm-wikitila/references/onboarding-and-upgrade.md`.
   - Keep a short cross-reference note where `§0b` used to be (preserving heading/link discoverability for existing bookmarks).
   - Update `§8 Entry block for the vault` to match `skills/llm-wikitila/references/vault-entry-block.md` verbatim (preserving `test_doku_ohne_feste_messwerte` invariants: `"Stock and graph figures"` / `"Bestands- und Graph-Zahlen"` and `"graphify-out/"` under `Never:` / `Nie:`).
2. **`README.md` & `README.de.md`:**
   - Add `inspect` to the module/command overview and link to the Universal Bootstrap Prompt in `docs/agentic-setup.{en,de}.md` (so both humans and agents immediately see the single entry point for fresh folders, existing Second Brains, and upgrades).
3. **`test_wikitila.py` — Drift Guardian Test:**
   - Add `test_onboarding_und_entry_block_synchron`: asserts that `skills/llm-wikitila/SKILL.md`, `skills/llm-wikitila/references/onboarding-and-upgrade.md`, `skills/llm-wikitila/references/vault-entry-block.md`, `docs/agentic-setup.en.md`, and `docs/agentic-setup.de.md` all reference `inspect`, `preflight`, `verify`, `triage`, `local_only`/`cloud: deny`, and live `status` retrieval.

## Steps

- [x] 1. Owner approves Decisions `E1–E5` below; update ADR-020 status to `accepted` and register in `pm/adr/INDEX.md` + `pm/BACKLOG.md` (`B-085`–`B-088`).
- [x] 2. Implement `inspect_ordner()` + `cmd_inspect()` + CLI subcommand `inspect` in `wikitila.py` (strictly read-only, masked, bounded frontmatter sample, `JSON_KEYS["inspect"]`).
- [x] 3. Add optional `ENTRY_BLOCK_VERALTET` (`hinweis`) in `doctor_befunde` and refresh `cmd_init` printed next-step text.
- [x] 4. Create `skills/llm-wikitila/references/onboarding-and-upgrade.md` and `skills/llm-wikitila/references/vault-entry-block.md`; update `skills/llm-wikitila/SKILL.md`.
- [x] 5. Consolidate `docs/agentic-setup.{en,de}.md` to the single Universal Bootstrap Prompt + updated `v0.7.0+` §8 entry block; update `README.md` & `README.de.md`.
- [x] 6. Add unit tests in `test_wikitila.py` (`TestInspectAndOnboarding`, `TestJsonContract`, `test_maskierung_alle_befehle`, `test_onboarding_und_entry_block_synchron`).
- [x] 7. Run all six gates (`bash tools/gates.sh`), update `CHANGELOG.md` (`[Unreleased]`), `pm/STATUS.md`, `pm/BACKLOG.md`, and session note.

## Tests

New tests in `test_wikitila.py` (synthetic temp corpora via `neues_verzeichnis(self)`, zero network):
1. `test_inspect_greenfield_read_only`: empty temp dir → `mode == "greenfield"`, exit `0`, zero files created (`.wikitila/`, `wikitila.toml`, `authority_register.json` all absent afterwards).
2. `test_inspect_second_brain_migration`: temp dir with `.obsidian/`, `raw/`, `finance/`, `AGENTS.md`, frontmatter `status: evergreen` & `status: draft`, `.docx`, `.pdf`, `.html` → `mode == "second_brain_migration"`, detects `obsidian=True`, `notable_dirs.raw`, `notable_dirs.sensitive_candidates`, `observed_status_values`, `recommended_actions` contains `MAP_STATUS_VALUES` and `REVIEW_LOCAL_ONLY`.
3. `test_inspect_wikitila_upgrade`: initialized Wikitila folder with outdated `AGENTS.md` (mentions `wikitila.py` + `lint` only), stale register entry, unused `note` word, missing `graphify-out/` in `.gitignore` → `mode == "wikitila_upgrade"`, `entry_block_status == "outdated"`, `gitignore_missing` reports `graphify-out/`, `recommended_actions` includes `UPDATE_ENTRY_BLOCK` and `MIGRATE_REGISTER_ALIASES`.
4. `test_inspect_maskierung_und_json_contract`: secret embedded in a frontmatter status/value is masked in `inspect` text & `--json`; `JSON_KEYS["inspect"]` matches exactly in `TestJsonContract`; `inspect` included in `test_maskierung_alle_befehle`.
5. `test_doctor_entry_block_veraltet_hinweis`: `doctor` emits `ENTRY_BLOCK_VERALTET` at level `hinweis` (exit `0`) when `AGENTS.md` has legacy entry block, and clears it once updated.
6. `test_onboarding_und_entry_block_synchron`: verifies Skill, reference files, and `docs/agentic-setup.{en,de}.md` stay in sync on `inspect`, `preflight`, `verify`, `triage`, `local_only`/`cloud: deny`.

## Risks / Rollback

- **Risk 1 (Large vault scan latency):** Scanning frontmatter of 10,000+ Markdown files could slow down `inspect`.
  - *Mitigation:* Hard cap `--sample-limit 500` and `4096`-byte prefix read per file; never parse Office/PDF contents during `inspect` (counts extensions only).
- **Risk 2 (False positives on `sensitive_candidates`):** Folder names like `private/` or `contracts/` are heuristics, not truth.
  - *Mitigation:* Always classified as `priority: "ask_owner"` — never auto-written into `[privacy] local_only` without explicit human confirmation.
- **Risk 3 (Existing doc links to `#0b-upgrade-prompt`):** External links might target the old `§0b` section.
  - *Mitigation:* Retain a compact redirect anchor or note under `§0` pointing to the Universal Bootstrap Prompt.
- **Rollback:** Purely additive subcommand (`inspect`) + skill/doc updates. `INDEX_FORMAT` stays `5`; existing CLI commands and JSON schemas remain untouched; reverting the PR restores the prior state cleanly with zero index migration.

## Result (after completion)

- Implemented all four work packages (`B-085`–`B-088`, ADR-020) cleanly on branch `feat/universal-onboarding-and-upgrade`.
- `bash tools/gates.sh`: all six gates passed (`Ran 222 tests OK`, `ruff check --isolated --select F .` clean, demo build/catalog `R@10 1.00 / MRR 1.000`, `lint --all` 4/4 compliant, `LC_ALL=C` `Ran 222 tests OK`).
- Zero deviations from the specification; `INDEX_FORMAT` remains `5` and existing JSON/CLI contracts remain untouched.
