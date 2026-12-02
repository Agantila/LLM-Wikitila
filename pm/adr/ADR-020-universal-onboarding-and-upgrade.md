# ADR-020: Universal Onboarding, Second-Brain Transition & Upgrade Architecture

**Status:** accepted (2026-12-02, E1–E5) · **Date:** 2026-12-02 · **Reference:** B-085, B-086, B-087, B-088

## Context

LLM-Wikitila's current onboarding relies on two separate 60-line prose prompts in `docs/agentic-setup.{en,de}.md` (`§0 Setup prompt` and `§0b Upgrade prompt`), plus a vault entry block (`§8`) and `skills/llm-wikitila/SKILL.md`. After `v0.7.0` and ADR-019 (`verify`, `triage`, `preflight`, `search --refresh`, `stale_after` enforcement, unified cloud privacy boundary, `REGISTER_NOTE_OHNE_WIRKUNG`, `meta.processing` fingerprint), four structural defects became evident:

1. **Four-way documentation drift:** `§0b` and `§8` missed `preflight`, `verify`, `triage`, `search --refresh`, `local_only`/`cloud: deny`, and `v0.7.0` alias migration, causing newly onboarded agents to install an outdated write contract into target vaults.
2. **Legacy `.sbs/` bias instead of generic Second-Brain transition:** `§0b` focuses on historical `sbs_search.py`/`.sbs/` artifacts rather than generic Second-Brain folders (Obsidian/PARA, Karpathy-style LLM wikis, AIOS `inbox/`/`raw/`/`wiki/`/`archive/` layouts, existing frontmatter status vocabularies, sensitive folders, or legacy vector/RAG scripts).
3. **No structured Wikitila version-upgrade path:** Existing Wikitila installations (`0.5.x`/`0.6.x → 0.7.x+`) need deterministic detection of `INDEX_FORMAT` jumps, `meta.processing` changes, `REGISTER_NOTE_OHNE_WIRKUNG`, missing `.gitignore` entries (`graphify-out/`), and outdated vault `AGENTS.md`/`CLAUDE.md` entry blocks.
4. **LLM guesswork instead of deterministic inspection:** Long text prompts ask agents to manually invent an inventory before asking owner questions; agents routinely skip steps or miss hidden folders, Office/PDF counts, or existing frontmatter conventions.

## Decision

Adopt a **three-layer universal onboarding and upgrade architecture** aligned with ADR-001 (deterministic stdlib code first, zero model in runtime path, single source of truth):

1. **Layer 1 — Deterministic read-only inspection (`wikitila.py inspect`):**
   - Pure Python standard-library subcommand (`wikitila.py --root <dir> inspect [--json]`), strictly read-only (never writes files or creates `.wikitila/`), exit code `0` on success (`2` on invalid path/config).
   - Classifies any target folder into exactly one mode:
     - `greenfield` (new/minimal folder)
     - `second_brain_migration` (existing vault/Second Brain without Wikitila)
     - `wikitila_upgrade` (existing Wikitila installation)
   - Reports platform/runtime capabilities (`fts5_available`, `pypdf_available`, `is_git_repo`, `cloud_drive`), corpus inventory (`in_scope_by_ext`, `hidden_indexable_dirs`, `legacy_office_count`, `html_count`), Second-Brain signals (`obsidian`, `legacy_sbs`, `entry_files`, `entry_block_status`, `notable_dirs`, bounded `frontmatter_sample` of observed `status` values & keys), Wikitila upgrade state (`index_format`, `format_current`, `options_changed`, `register_*`, `gitignore_missing`, `graph_legacy_cache`), and machine-readable `recommended_actions` (`required` vs. `ask_owner`).
   - All emitted strings pass through `ausgabe_maskierung(cfg)`; JSON schema is locked in `JSON_KEYS["inspect"]` (`TestJsonContract`).
   - Optional non-blocking `doctor` info hint (`ENTRY_BLOCK_VERALTET`, level `hinweis`, exit 0) when a target `AGENTS.md`/`CLAUDE.md` references `wikitila.py` but lacks current write-gate commands (`preflight`/`verify`/`triage`).
2. **Layer 2 — Skill as Single Source of Truth (`skills/llm-wikitila/`):**
   - `skills/llm-wikitila/SKILL.md` becomes the concise master entry point referencing `wikitila.py inspect --json`.
   - `skills/llm-wikitila/references/onboarding-and-upgrade.md` holds the modular three-mode playbook (`greenfield`, `second_brain_migration`, `wikitila_upgrade`) with mandatory owner decision gates before any write.
   - `skills/llm-wikitila/references/vault-entry-block.md` holds the canonical `v0.7.0+` vault entry block (`search`, `check`/`--refresh`, 4-status contract, `preflight`, `verify`, `triage`, `local_only`/`cloud: deny`, live `status` rule).
3. **Layer 3 — One Concise Universal Bootstrap Prompt (`docs/agentic-setup.{en,de}.md` & `README.md`):**
   - Replace the separate 60-line Setup and Upgrade prompts with **one concise (~20-line) Universal Bootstrap Prompt** covering new setup, Second-Brain transition, and version upgrades alike by delegating detailed procedures to `inspect --json` and `skills/llm-wikitila/`.
   - Guard against future drift via a unit test (`test_onboarding_und_entry_block_synchron`) verifying that `SKILL.md`, `references/vault-entry-block.md`, and `docs/agentic-setup.{en,de}.md` stay synchronized on core commands and contracts.

## Alternatives

- **Alternative A — Expand the existing Markdown Upgrade Prompt only (docs-only):**
  - *Rejected as sole solution:* Keeps 4 redundant copies that drift on every release, relies on LLM guesswork for inventory/mode detection, and grows prompts past 80+ lines where agents skip steps. (Can still be chosen as a minimal Phase-1 subset via Decision `E1`.)
- **Alternative B — Overload `doctor` to handle pre-installation onboarding:**
  - *Rejected:* `doctor` is an operational health gate returning exit `1` on `INDEX_FEHLT`; mixing pre-install Second-Brain discovery into `doctor` blurs its contract and violates ADR-007 clarity. `inspect` stays read-only with exit `0`, while `doctor` remains the post-install acceptance gate.
- **Alternative C — Interactive TUI wizard inside `wikitila.py init`:**
  - *Rejected:* Breaks non-interactive CI/agent harnesses (`stdin` blocking) and violates UNIX scriptability. `inspect --json` serves both humans (readable summary) and agents (structured decision input).

## Consequences

- **Positive:** One timeless entry prompt for all three user journeys; zero guesswork on existing Second-Brain conventions (frontmatter status values, `raw/`/`archive/` split, sensitive folders, legacy `.sbs/`); deterministic upgrade checklists across future versions; CI-enforced sync between Skill and docs.
- **Negative / Trade-offs:** Adds one new read-only CLI subcommand (`inspect`, ~140–180 LOC stdlib) and two reference files under `skills/llm-wikitila/references/`. Bounded frontmatter sampling (capped at e.g. 500 Markdown files and first 4 KB per file) keeps runtime sub-second even on 10k-file vaults.
- **Compatibility:** Strictly additive (`INDEX_FORMAT` unchanged; existing `init`, `doctor`, `check`, `search` contracts unchanged). Existing `docs/agentic-setup.{en,de}.md` anchors remain valid via clean section headings.
